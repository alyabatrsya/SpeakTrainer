import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

print("=== SEMUA AVAILABLE MODELS ===")
models = client.models.list()
for model in models.data:
    print(f"  - {model.id}")

print(f"\nTotal models: {len(models.data)}")