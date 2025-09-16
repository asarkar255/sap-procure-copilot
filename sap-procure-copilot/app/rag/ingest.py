from pathlib import Path
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma
from dotenv import load_dotenv
load_dotenv()


DOCS_DIR = Path("knowledge_base")
PERSIST_DIR = "chroma_store"
COLLECTION = "procurekb"

def main():
    loaders = []
    if DOCS_DIR.exists():
        loaders.append(DirectoryLoader(str(DOCS_DIR), glob="**/*.txt", loader_cls=TextLoader, show_progress=True))
    else:
        DOCS_DIR.mkdir(parents=True, exist_ok=True)
        (DOCS_DIR / "start.txt").write_text("Procurement SOPs: Approval thresholds: <=50000 INR: L1, >50000: L2. ...")
        loaders.append(TextLoader(str(DOCS_DIR / "start.txt"), encoding="utf-8"))

    docs = []
    for loader in loaders:
        docs.extend(loader.load())

    splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=120)
    chunks = splitter.split_documents(docs)

    vs = Chroma.from_documents(
        documents=chunks,
        embedding=OpenAIEmbeddings(),
        collection_name=COLLECTION,
        persist_directory=PERSIST_DIR,
    )
    print(f"persisted Vector Store at {PERSIST_DIR}")

if __name__ == "__main__":
    main()
