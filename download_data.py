import os

# Keep the data inside the project instead of ~/.cache/kagglehub (must be set before importing kagglehub)
os.environ.setdefault("KAGGLEHUB_CACHE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))

import kagglehub

path = kagglehub.competition_download("gemma-4-developer-agent")
print("Path to competition files:", path)
