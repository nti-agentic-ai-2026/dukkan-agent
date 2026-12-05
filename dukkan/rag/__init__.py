"""Retrieval over the Dukkan policy files (Session 2).

chunking.py   split a policy file into chunks with metadata
embeddings.py turn text into vectors with a multilingual model
store.py      connect to Qdrant and create the collection
ingest.py     run once: chunk, embed and store every policy file
search.py     the search_policies tool the agents call (Lab 2a)
"""
