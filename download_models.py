from sentence_transformers import SentenceTransformer
from transformers import pipeline
import os

def main():
    """
    Downloads and caches the AI models to a local directory.
    This script is run once during the Docker image build process.
    """
    # Define the path where models will be stored inside the container
    cache_dir = "/app/models"
    if not os.path.exists(cache_dir):
        os.makedirs(cache_dir)

    print(f"--- Downloading models to {cache_dir} ---")

    # Download and cache the SentenceTransformer model
    print("Downloading SentenceTransformer: all-MiniLM-L6-v2...")
    SentenceTransformer('all-MiniLM-L6-v2', cache_folder=cache_dir)
    print("SentenceTransformer model downloaded.")

    # Download and cache the summarization model
    print("Downloading Summarizer: sshleifer/distilbart-cnn-12-6...")
    pipeline("summarization", model="sshleifer/distilbart-cnn-12-6", model_kwargs={"cache_dir": cache_dir})
    print("Summarizer model downloaded.")

    print("--- All models have been downloaded successfully. ---")

if __name__ == "__main__":
    main()