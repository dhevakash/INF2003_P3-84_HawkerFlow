"""Offline English sentiment baseline; compound score is NOT a confidence value."""
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

METHOD = 'vader-3.3.2'


@lru_cache(maxsize=1)
def analyser():
    return SentimentIntensityAnalyzer()


def analyse_text(text):
    cleaned = text.removeprefix('[Sample review]').strip()
    score = analyser().polarity_scores(cleaned)['compound']
    return {'label': 'positive' if score >= .05 else 'negative' if score <= -.05 else 'neutral',
            'score': score, 'method': METHOD,
            'text_hash': sha256(text.encode()).hexdigest(), 'analysed_at': datetime.now(timezone.utc)}


def backfill_sentiment(collection):
    changed = 0
    for review in collection.find({}, {'text': 1, 'sentiment_analysis': 1}):
        text = review['text']
        current = review.get('sentiment_analysis', {})
        if current.get('method') == METHOD and current.get('text_hash') == sha256(text.encode()).hexdigest():
            continue
        result = collection.update_one({'_id': review['_id'], 'text': text},
            {'$set': {'sentiment_analysis': analyse_text(text)}})
        changed += result.modified_count
    return changed
