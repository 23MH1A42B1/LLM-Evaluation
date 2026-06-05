import os
import argparse
from dotenv import load_dotenv

# Load .env file
load_dotenv()

class Config:
    def __init__(self):
        self.parser = argparse.ArgumentParser(description="LLM Evaluation Harness")
        self.parser.add_argument("--provider", type=str, default=os.getenv("TARGET_PROVIDER", "mock"),
                                 choices=["mock", "openai", "groq", "anthropic"],
                                 help="LLM provider under test")
        self.parser.add_argument("--model", type=str, default=os.getenv("TARGET_MODEL", "mock-target"),
                                 help="Model name under test")
        self.parser.add_argument("--judge-provider", type=str, default=os.getenv("JUDGE_PROVIDER", "mock"),
                                 choices=["mock", "openai", "groq"],
                                 help="LLM judge provider")
        self.parser.add_argument("--judge-model", type=str, default=os.getenv("JUDGE_MODEL", "mock-judge"),
                                 help="LLM judge model name")
        self.parser.add_argument("--db-path", type=str, default=os.getenv("DATABASE_PATH", "eval_results.db"),
                                 help="SQLite database path")
        self.parser.add_argument("--mock-error-rate", type=float, default=float(os.getenv("MOCK_ERROR_RATE", "0.15")),
                                 help="Mock provider failure/error rate (0.0 to 1.0)")
        self.parser.add_argument("--dataset", type=str, default="dataset.json",
                                 help="Path to dataset JSON file")

        # Parse known arguments so it doesn't break if run in testing frameworks or notebooks
        self.args, _ = self.parser.parse_known_args()

        # Expose fields
        self.TARGET_PROVIDER = self.args.provider
        self.TARGET_MODEL = self.args.model
        self.JUDGE_PROVIDER = self.args.judge_provider
        self.JUDGE_MODEL = self.args.judge_model
        self.DATABASE_PATH = self.args.db_path
        self.MOCK_ERROR_RATE = self.args.mock_error_rate
        self.DATASET_PATH = self.args.dataset

        # Load API keys
        self.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
        self.GROQ_API_KEY = os.getenv("GROQ_API_KEY")
        self.ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

        # Validate API keys if not in mock mode
        if self.TARGET_PROVIDER == "openai" and not self.OPENAI_API_KEY:
            print("WARNING: TARGET_PROVIDER is 'openai' but OPENAI_API_KEY is not set.")
        if self.TARGET_PROVIDER == "groq" and not self.GROQ_API_KEY:
            print("WARNING: TARGET_PROVIDER is 'groq' but GROQ_API_KEY is not set.")
        if self.TARGET_PROVIDER == "anthropic" and not self.ANTHROPIC_API_KEY:
            print("WARNING: TARGET_PROVIDER is 'anthropic' but ANTHROPIC_API_KEY is not set.")
        if self.JUDGE_PROVIDER == "openai" and not self.OPENAI_API_KEY:
            print("WARNING: JUDGE_PROVIDER is 'openai' but OPENAI_API_KEY is not set.")
        if self.JUDGE_PROVIDER == "groq" and not self.GROQ_API_KEY:
            print("WARNING: JUDGE_PROVIDER is 'groq' but GROQ_API_KEY is not set.")

config = Config()
