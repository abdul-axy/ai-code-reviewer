import os
import chromadb
from sentence_transformers import SentenceTransformer

# ============================================
# RAG ENGINE
# ============================================

# Initialize the embedding model
model = SentenceTransformer('all-MiniLM-L6-v2')

# Initialize ChromaDB
chroma_client = chromadb.PersistentClient(path="./chroma_db")

# Create or get the collection
collection = chroma_client.get_or_create_collection(
    name="code_knowledge_base",
    metadata={"hnsw:space": "cosine"}
)

def load_knowledge_base():
    """Load all text files from rag_data folder into ChromaDB"""
    
    rag_folder = "./rag_data"
    
    if not os.path.exists(rag_folder):
        print("rag_data folder not found!")
        return
    
    # Check if already loaded
    if collection.count() > 0:
        print(f"Knowledge base already loaded with {collection.count()} chunks!")
        return
    
    documents = []
    ids = []
    counter = 0
    
    for filename in os.listdir(rag_folder):
        if filename.endswith(".txt"):
            filepath = os.path.join(rag_folder, filename)
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            
            # Split into chunks of ~200 words
            words = content.split()
            chunk_size = 100
            
            for i in range(0, len(words), chunk_size):
                chunk = " ".join(words[i:i+chunk_size])
                if chunk.strip():
                    documents.append(chunk)
                    ids.append(f"doc_{counter}")
                    counter += 1
    
    if documents:
        collection.add(
            documents=documents,
            ids=ids
        )
        print(f"Knowledge base loaded with {len(documents)} chunks!")

def retrieve_context(code, language, n_results=3):
    """Retrieve relevant context from knowledge base for given code"""
    
    if collection.count() == 0:
        return ""
    
    # Query the knowledge base
    query = f"{language} code review: {code[:200]}"
    
    results = collection.query(
        query_texts=[query],
        n_results=min(n_results, collection.count())
    )
    
    if results and results['documents']:
        context = "\n\n".join(results['documents'][0])
        return context
    
    return ""

# Load knowledge base when module is imported
load_knowledge_base()