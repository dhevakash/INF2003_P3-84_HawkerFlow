"""HTTPS smoke checks; credentials stay in memory and never enter evidence or URLs."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import socket
import ssl

import httpx
import certifi


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--credentials',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    origin='https://3.27.224.75'
    checks=[]
    def check(name,passed): checks.append({'check':name,'passed':bool(passed)})
    # Use the same public CA bundle as HTTPX, with full hostname/date validation.
    context=ssl.create_default_context(cafile=certifi.where())
    with socket.create_connection(('3.27.224.75',443),timeout=10) as raw:
        with context.wrap_socket(raw,server_hostname='3.27.224.75') as tls:
            certificate=tls.getpeercert()
            protocol=tls.version()
    check('trusted_ip_san',('IP Address','3.27.224.75') in certificate['subjectAltName'])
    check('certificate_not_expired',ssl.cert_time_to_seconds(certificate['notAfter'])>datetime.now(timezone.utc).timestamp())
    with httpx.Client(timeout=30,verify=context,trust_env=False) as client:
        response=client.get('http://3.27.224.75/',follow_redirects=False)
        check('http_redirects_to_https',response.status_code==301 and response.headers.get('location')==origin+'/')
        check('public_home_200',client.get(origin+'/').status_code==200)
        for path in ('/api/ready','/api/health','/docs','/redoc','/openapi.json'):
            check('private_or_disabled_'+path.replace('/','_'),client.get(origin+path).status_code==404)
    accounts=json.loads(args.credentials.read_text())['accounts']
    expected_customers={r['customer_id']:r['email'] for r in accounts if r['role']=='customer'}
    for role in ('customer','staff','admin'):
        account=next(row for row in accounts if row['role']==role and row['active'])
        with httpx.Client(base_url=origin,timeout=30,verify=context,trust_env=False) as client:
            response=client.post('/api/auth/login',headers={'X-HawkerFlow-Browser-Session':'1'},
                                 json={'email':account['email'],'password':account['password']})
            check(role+'_actual_password_login',response.status_code==200 and response.json().get('role')==role)
            cookie=response.headers.get('set-cookie','').lower()
            check(role+'_secure_httponly_strict_cookie',all(value in cookie for value in ('secure','httponly','samesite=strict','path=/api')))
            check(role+'_token_absent_from_browser_response','access_token' not in response.json())
            token=client.cookies.get('hawkerflow_session')
            client.get('/')
            check(role+'_cookie_identity_after_page_request',client.get('/api/auth/me').json().get('role')==role)
            check(role+'_menu',client.get('/api/menu').status_code==200)
            check(role+'_orders',client.get('/api/orders?paged=true').status_code==200)
            check(role+'_loyalty',client.get('/api/loyalty?paged=true').status_code==200)
            expected=403 if role=='customer' else 200
            for path in ('/api/stock','/api/analytics/stock-forecast','/api/analytics/sql','/api/analytics/mongo','/api/analytics/yelp'):
                result=client.get(path)
                check(role+'_'+path.replace('/','_'),result.status_code==expected)
                if path.endswith('/yelp') and role!='customer':
                    payload=result.json()
                    check(role+'_yelp_confusion_1000',payload.get('total')==1000 and sum(c['count'] for c in payload.get('confusion',[]))==1000)
            check(role+'_account_permissions',client.get('/api/accounts').status_code==(200 if role=='admin' else 403))
            if role!='customer':
                customers=client.get('/api/customers').json()
                check(role+'_all_reconciled_customer_emails',len(customers)==50 and all(expected_customers.get(row['id'])==row['email'] for row in customers))
                check(role+'_realistic_customer_names',all(not row['name'].startswith('Customer ') for row in customers))
            check(role+'_foreign_origin_logout_denied',client.post('/api/auth/logout',headers={'Origin':'https://foreign.invalid'}).status_code==403)
            check(role+'_session_survives_csrf_rejection',client.get('/api/auth/me').status_code==200)
            check(role+'_logout',client.post('/api/auth/logout',headers={'Origin':origin,'X-Forwarded-Proto':'http'}).status_code==204)
            check(role+'_logout_cookie_cleared',client.cookies.get('hawkerflow_session') is None)
            check(role+'_obsolete_session_rejected',client.get('/api/auth/me',headers={'Authorization':'Bearer '+token}).status_code==401)
    with httpx.Client(base_url=origin,timeout=15,verify=context,trust_env=False) as client:
        rate_statuses=[client.post('/api/auth/login',json={'email':'phase7e-nonexistent@example.invalid','password':'not-a-real-account-password'}).status_code for _ in range(8)]
    check('nginx_login_rate_limiting_429',429 in rate_statuses)
    ports={}
    for port in (22,8080,3306,27017):
        try:
            with socket.create_connection(('3.27.224.75',port),timeout=3): ports[str(port)]=True
        except OSError: ports[str(port)]=False
    check('ssh_reachable_from_authorised_client',ports['22'])
    check('no_direct_application_or_database_ports',not any(ports[str(p)] for p in (8080,3306,27017)))
    result={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'passed':all(c['passed'] for c in checks),
            'checks':checks,'tls_protocol':protocol,'certificate':certificate,'trust_store':'Certifi public CA bundle; certificate validation enabled','port_reachability':ports,
            'login_rate_statuses':rate_statuses,'no_operational_crud_performed':True,
            'intentional_mutations':'Logout increments selected accounts session_version only.'}
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({'passed':result['passed'],'checks':len(checks),'failed':[c['check'] for c in checks if not c['passed']]}))
    raise SystemExit(0 if result['passed'] else 1)


if __name__=='__main__': main()
