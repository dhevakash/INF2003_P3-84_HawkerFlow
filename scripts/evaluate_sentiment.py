"""Small, manually labelled English spot-check; not a representative accuracy claim."""
import csv
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services.sentiment import analyse_text, METHOD


def main():
    root=Path(__file__).resolve().parents[1]
    with (root/'data/sentiment_validation.csv').open(encoding='utf-8') as stream:
        examples=list(csv.DictReader(stream))
    predictions=[]
    matrix={expected:{predicted:0 for predicted in ['positive','neutral','negative']} for expected in ['positive','neutral','negative']}
    for row in examples:
        result=analyse_text(row['text']);predicted=result['label'];expected=row['expected_label']
        matrix[expected][predicted]+=1
        predictions.append({**row,'predicted_label':predicted,'score':result['score'],'correct':expected==predicted})
    report={'method':METHOD,'examples':len(examples),'correct':sum(row['correct'] for row in predictions),
        'confusion_matrix':matrix,'predictions':predictions,
        'limitations':'24 manually authored English spot-checks; not independent real-customer evaluation. Sarcasm, mixed feedback and Singlish can fail. Compound is not confidence.'}
    report['spot_check_accuracy']=report['correct']/len(examples)
    target=root/'evidence/sentiment_evaluation.json';target.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({key:value for key,value in report.items() if key!='predictions'},indent=2))


if __name__=='__main__':main()
