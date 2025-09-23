# download_models.py

from transformers import pipeline
from sentence_transformers import SentenceTransformer

def download_all_models():
    """
    Downloads and caches all the necessary AI models.
    This script is run during the Docker build process.
    """
    cache_dir = "/app/models"
    print(f"--- Starting model download to cache directory: {cache_dir} ---")

    # 1. Download Sentence Transformer for clustering
    print("--> [1/3] Downloading clustering model (all-MiniLM-L6-v2)...")
    SentenceTransformer('all-MiniLM-L6-v2', cache_folder=cache_dir)
    print("--> [1/3] Clustering model downloaded.")

    # 2. Download DistilBART for summarization
    print("--> [2/3] Downloading summarization model (sshleifer/distilbart-cnn-12-6)...")
    pipeline("summarization", model="sshleifer/distilbart-cnn-12-6", model_kwargs={"cache_dir": cache_dir})
    print("--> [2/3] Summarization model downloaded.")

    # 3. --- NEW: Download Flan-T5 for the advanced bias comparison ---
    print("--> [3/3] Downloading comparison model (google/flan-t5-base)...")
    pipeline("text2text-generation", model="google/flan-t5-base", model_kwargs={"cache_dir": cache_dir})
    print("--> [3/3] Comparison model downloaded.")

    print("--- All models have been downloaded successfully. ---")

if __name__ == "__main__":
    download_all_models()

