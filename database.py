import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

DB_PATH = 'digit_recognition.db'


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_column_names(cursor: sqlite3.Cursor, table_name: str) -> List[str]:
    cursor.execute(f"PRAGMA table_info({table_name})")
    return [row[1] for row in cursor.fetchall()]


def migrate_database():
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS recognition_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            predicted_digit INTEGER NOT NULL,
            confidence REAL NOT NULL,
            features TEXT,
            image_thumbnail TEXT
        )
    ''')
    
    existing_columns = get_column_names(cursor, 'recognition_history')
    
    new_columns = [
        ('image_data', 'TEXT'),
        ('stroke_data', 'TEXT'),
        ('user_label', 'TEXT'),
        ('classifier_type', 'TEXT'),
        ('labeled_at', 'TEXT')
    ]
    
    for col_name, col_type in new_columns:
        if col_name not in existing_columns:
            try:
                cursor.execute(f'ALTER TABLE recognition_history ADD COLUMN {col_name} {col_type}')
            except sqlite3.OperationalError:
                pass
    
    conn.commit()
    conn.close()


def init_db():
    migrate_database()


def save_recognition_result(
    predicted_digit: int,
    confidence: float,
    features: Optional[Dict[str, Any]] = None,
    image_thumbnail: Optional[str] = None,
    image_data: Optional[str] = None,
    stroke_data: Optional[Dict[str, Any]] = None,
    classifier_type: str = 'mock'
) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO recognition_history 
        (timestamp, predicted_digit, confidence, features, image_thumbnail, 
         image_data, stroke_data, classifier_type)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        datetime.now().isoformat(),
        predicted_digit,
        confidence,
        json.dumps(features) if features else None,
        image_thumbnail,
        image_data,
        json.dumps(stroke_data) if stroke_data else None,
        classifier_type
    ))
    record_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return record_id


def update_user_label(record_id: int, label: Optional[str]) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    
    if label is None:
        cursor.execute('''
            UPDATE recognition_history 
            SET user_label = NULL, labeled_at = NULL 
            WHERE id = ?
        ''', (record_id,))
    else:
        cursor.execute('''
            UPDATE recognition_history 
            SET user_label = ?, labeled_at = ? 
            WHERE id = ?
        ''', (label, datetime.now().isoformat(), record_id))
    
    updated = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return updated


def get_all_history(limit: Optional[int] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    query = '''
        SELECT id, timestamp, predicted_digit, confidence, features, 
               image_thumbnail, image_data, stroke_data, user_label, 
               classifier_type, labeled_at
        FROM recognition_history
        ORDER BY timestamp DESC
    '''
    if limit:
        query += f' LIMIT {limit}'
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()
    
    history = []
    for row in rows:
        record = dict(row)
        if record.get('features'):
            record['features'] = json.loads(record['features'])
        if record.get('stroke_data'):
            record['stroke_data'] = json.loads(record['stroke_data'])
        history.append(record)
    return history


def get_history_by_id(record_id: int) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, timestamp, predicted_digit, confidence, features, 
               image_thumbnail, image_data, stroke_data, user_label, 
               classifier_type, labeled_at
        FROM recognition_history
        WHERE id = ?
    ''', (record_id,))
    row = cursor.fetchone()
    conn.close()
    
    if row is None:
        return None
    
    record = dict(row)
    if record.get('features'):
        record['features'] = json.loads(record['features'])
    if record.get('stroke_data'):
        record['stroke_data'] = json.loads(record['stroke_data'])
    return record


def clear_all_history() -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM recognition_history')
    deleted_count = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted_count


def get_history_count() -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM recognition_history')
    count = cursor.fetchone()[0]
    conn.close()
    return count


def get_statistics() -> Dict[str, Any]:
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM recognition_history')
    total = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM recognition_history WHERE user_label IS NOT NULL')
    labeled = cursor.fetchone()[0]
    
    cursor.execute('''
        SELECT COUNT(*) FROM recognition_history 
        WHERE user_label = 'correct'
    ''')
    correct = cursor.fetchone()[0]
    
    cursor.execute('''
        SELECT COUNT(*) FROM recognition_history 
        WHERE user_label = 'wrong'
    ''')
    wrong = cursor.fetchone()[0]
    
    cursor.execute('''
        SELECT predicted_digit, 
               COUNT(*) as total,
               SUM(CASE WHEN user_label = 'correct' THEN 1 ELSE 0 END) as correct_count,
               SUM(CASE WHEN user_label = 'wrong' THEN 1 ELSE 0 END) as wrong_count,
               AVG(confidence) as avg_confidence
        FROM recognition_history
        GROUP BY predicted_digit
        ORDER BY predicted_digit
    ''')
    by_digit = []
    for row in cursor.fetchall():
        digit_stats = {
            'digit': row[0],
            'total': row[1],
            'correct_count': row[2],
            'wrong_count': row[3],
            'avg_confidence': round(row[4], 3) if row[4] else 0
        }
        if digit_stats['correct_count'] + digit_stats['wrong_count'] > 0:
            digit_stats['accuracy'] = round(
                digit_stats['correct_count'] / (digit_stats['correct_count'] + digit_stats['wrong_count']), 
                3
            )
        else:
            digit_stats['accuracy'] = None
        by_digit.append(digit_stats)
    
    cursor.execute('''
        SELECT classifier_type,
               COUNT(*) as total,
               SUM(CASE WHEN user_label = 'correct' THEN 1 ELSE 0 END) as correct_count,
               SUM(CASE WHEN user_label = 'wrong' THEN 1 ELSE 0 END) as wrong_count
        FROM recognition_history
        GROUP BY classifier_type
    ''')
    by_classifier = []
    for row in cursor.fetchall():
        clf_stats = {
            'classifier_type': row[0],
            'total': row[1],
            'correct_count': row[2],
            'wrong_count': row[3]
        }
        if clf_stats['correct_count'] + clf_stats['wrong_count'] > 0:
            clf_stats['accuracy'] = round(
                clf_stats['correct_count'] / (clf_stats['correct_count'] + clf_stats['wrong_count']), 
                3
            )
        else:
            clf_stats['accuracy'] = None
        by_classifier.append(clf_stats)
    
    conn.close()
    
    accuracy = None
    if labeled > 0:
        accuracy = round(correct / labeled, 3)
    
    return {
        'total_recognitions': total,
        'labeled_count': labeled,
        'unlabeled_count': total - labeled,
        'correct_count': correct,
        'wrong_count': wrong,
        'accuracy': accuracy,
        'by_digit': by_digit,
        'by_classifier': by_classifier
    }
