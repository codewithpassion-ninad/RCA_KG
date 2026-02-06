import os
import csv
from typing import List
from dotenv import load_dotenv

# Core LangChain
from langchain_openai import ChatOpenAI
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Modern Chain Imports
from langchain_classic.chains import create_retrieval_chain
from langchain_classic.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate

load_dotenv(override=True)

def load_csv_as_texts(file_path: str) -> List[str]:
    """Load CSV and return a list of formatted strings (one per row)."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File {file_path} not found.")
    
    formatted_rows = []
    with open(file_path, 'r', encoding='utf-8') as file:
        csv_reader = csv.DictReader(file)
        for row in csv_reader:
            # Create a string representation: "Column1: Value, Column2: Value..."
            row_str = " | ".join([f"{k}: {v}" for k, v in row.items()])
            formatted_rows.append(row_str)
    return formatted_rows

def setup_rag_system(csv_file: str):
    # 1. Load and Split
    texts = load_csv_as_texts(csv_file)
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
    docs = text_splitter.create_documents(texts)
    
    # 2. Embeddings & Vector Store
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    vectorstore = FAISS.from_documents(docs, embeddings)
    retriever = vectorstore.as_retriever(search_kwargs={"k": 3})

    # 3. LLM Setup (Groq via OpenAI wrapper)
    llm = ChatOpenAI(
        api_key=os.environ.get("GROQ_API_KEY"),
        base_url="https://api.groq.com/openai/v1",
        model_name="llama-3.1-8b-instant"
    )

    # 4. Define the Prompt Template
    system_prompt = (
        "You are an expert data analyst. Use the provided CSV context to answer the user's question. "
        "If the answer isn't in the context, say you don't know. "
        "\n\n"
        "Context: {context}"
    )
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{input}"),
    ])

    # 5. Create the Chains
    # combine_docs_chain defines HOW to handle the retrieved documents
    combine_docs_chain = create_stuff_documents_chain(llm, prompt)
    
    # retrieval_chain links the retriever to the document chain
    rag_chain = create_retrieval_chain(retriever, combine_docs_chain)
    
    return rag_chain

def main():
    csv_file = "C://Users//Ninad//Documents//rca_kg//logs//csv_files//5g_rca_events.csv"
    
    try:
        chain = setup_rag_system(csv_file)
        print("RAG System Active. Type 'exit' to stop.")
        
        while True:
            user_query = input("\nQuery: ")
            if user_query.lower() == 'exit': break
            
            # invoke() returns a dict with 'input', 'context', and 'answer'
            response = chain.invoke({"input": user_query})
            
            print(f"\nAnswer: {response['answer']}")
            
            print("\nSources Used:")
            for doc in response["context"]:
                print(f"- {doc.page_content[:100]}...")
                
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()


# User query:
# Query: The user is getting an alarm of N6 link down, troubleshoot the issue and find the root cause what and why it is happening.
# Also tell the solutions for the same. If the reason is unclear, suggest the possible reasons which could be the root cause of the issue.