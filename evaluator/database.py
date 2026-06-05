import sqlite3
import os
import csv
import pandas as pd
from datetime import datetime

class DatabaseManager:
    def __init__(self, db_path):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        """
        Creates tables if they don't exist.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Create runs table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    target_provider TEXT NOT NULL,
                    target_model TEXT NOT NULL,
                    judge_provider TEXT NOT NULL,
                    judge_model TEXT NOT NULL,
                    overall_accuracy REAL
                )
            """)
            
            # Create results table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS results (
                    run_id TEXT,
                    question_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    phrasing_index INTEGER NOT NULL,
                    phrasing_type TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    response TEXT NOT NULL,
                    score REAL NOT NULL,
                    raw_score TEXT NOT NULL,
                    reasoning TEXT,
                    PRIMARY KEY (run_id, question_id, phrasing_index),
                    FOREIGN KEY (run_id) REFERENCES runs (run_id) ON DELETE CASCADE
                )
            """)
            conn.commit()

    def create_run(self, run_id, target_provider, target_model, judge_provider, judge_model):
        """
        Inserts a new run record.
        """
        timestamp = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO runs (run_id, timestamp, target_provider, target_model, judge_provider, judge_model, overall_accuracy)
                VALUES (?, ?, ?, ?, ?, ?, NULL)
            """, (run_id, timestamp, target_provider, target_model, judge_provider, judge_model))
            conn.commit()

    def save_result(self, run_id, question_id, category, difficulty, phrasing_index, phrasing_type, prompt, response, score, raw_score, reasoning):
        """
        Inserts a result record for a specific question phrasing run.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO results (run_id, question_id, category, difficulty, phrasing_index, phrasing_type, prompt, response, score, raw_score, reasoning)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (run_id, question_id, category, difficulty, phrasing_index, phrasing_type, prompt, response, score, raw_score, reasoning))
            conn.commit()

    def update_run_accuracy(self, run_id, overall_accuracy):
        """
        Updates the overall accuracy of a run.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE runs SET overall_accuracy = ? WHERE run_id = ?
            """, (overall_accuracy, run_id))
            conn.commit()

    def export_run_to_csv(self, run_id, csv_path="eval_results.csv"):
        """
        Exports all results from a specific run to a CSV file.
        """
        with self._get_connection() as conn:
            # Load the results for this run into a pandas DataFrame
            query = """
                SELECT r.run_id, r.question_id, r.category, r.difficulty, 
                       r.phrasing_index, r.phrasing_type, r.prompt, 
                       r.response, r.score, r.raw_score, r.reasoning,
                       runs.target_provider, runs.target_model, runs.timestamp
                FROM results r
                JOIN runs ON r.run_id = runs.run_id
                WHERE r.run_id = ?
            """
            df = pd.read_sql_query(query, conn, params=[run_id])
            df.to_csv(csv_path, index=False)
            print(f"Exported run {run_id} to CSV at: {csv_path}")

    def get_latest_run_id(self):
        """
        Gets the run ID of the most recent evaluation run.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT run_id FROM runs ORDER BY timestamp DESC LIMIT 1")
            row = cursor.fetchone()
            return row[0] if row else None
