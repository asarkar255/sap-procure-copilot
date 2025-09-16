from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel, RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_chroma import Chroma
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain import hub
from app.tools.sap_odata import SapODataTool
from dotenv import load_dotenv
from langchain_core.runnables import RunnableLambda
load_dotenv()
COLLECTION = "procurekb"
PERSIST_DIR = "chroma_store"

SYSTEM = """You are a SAP Procurement Co-Pilot.
- Use the knowledge context for policy & process questions (RAG).
- For live SAP data or transactions, call sap_odata_tool with the correct OData path.
- Do not invent SAP fields. If required inputs are missing, ASK for them.
- Return concise results; include key IDs (PO/PR numbers)."""

QA_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM),
        ("human", "User request: {question}\n\nContext:\n{context}\n\nIf action is needed, call the OData tool."),
    ]
)

INTENT_TEMPLATES = {
    "GET_PO": "Get PO {PurchaseOrder} header via OData.",
    "GET_PO_ITEMS": "Get items for PO {PurchaseOrder} via OData.",
    "TRACK_PO_STATUS": "Track PO {PurchaseOrder} header + latest GR and Invoice via OData.",
    "LIST_PO": "List latest {top} purchase orders via OData ordered by CreationDate desc.",
    "SEARCH_PO": "Search POs where Supplier {Supplier} and from date {FromDate}.",
    "CREATE_PR": "Create PR via OData with header {header} and items {items}.",
    "LIST_PR": "List PRs created by {CreatedBy} top {top}.",
    "APPROVE_PR": "Approve PR {PurchaseRequisition} using ReleaseCode {ReleaseCode}.",
    "UPDATE_PO_ITEM": "Update PO {PurchaseOrder} item {PurchaseOrderItem} with fields {fields}.",
    "CANCEL_PO": "Cancel PO {PurchaseOrder} (set deletion flag).",
    "GET_VENDOR": "Get vendor {Supplier} basic data.",
    "SEARCH_VENDOR": "Search vendors where name contains {Query} top {top}.",
}

def format_from_intent(payload: dict) -> str | None:
    intent = payload.get("intent")
    slots = payload.get("slots", {})
    if not intent or intent not in INTENT_TEMPLATES:
        return None
    template = INTENT_TEMPLATES[intent]
    try:
        return template.format(**slots)
    except Exception:
        return template + f" SLOTS={slots}"

def build_retriever():
    embeddings = OpenAIEmbeddings()
    vs = Chroma(collection_name=COLLECTION, persist_directory=PERSIST_DIR, embedding_function=embeddings)
    return vs.as_retriever(search_kwargs={"k": 4})

def build_copilot_chain():
    retriever = build_retriever()
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

    setup = RunnableParallel(
        context=lambda x: "\n\n".join(d.page_content for d in retriever.get_relevant_documents(x["question"])),
        question=RunnablePassthrough() | (lambda x: x["question"]),
    )
    rag_only = setup | QA_PROMPT | llm | StrOutputParser()

    tools = [SapODataTool()]
    tool_prompt = hub.pull("hwchase17/openai-functions-agent")
    tool_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    agent = create_tool_calling_agent(tool_llm, tools, tool_prompt)
    executor = AgentExecutor(agent=agent, tools=tools, verbose=False, handle_parsing_errors=True)

    action_keywords = [
        "create po", "create pr", "post gr", "post goods receipt", "change po", "update",
        "approve", "release", "block vendor", "unblock vendor", "cancel", "delete",
        "get po", "get pr", "fetch", "read", "status", "track", "list", "vendor",
    ]

    def router(q: str) -> str:
        ql = q.lower()
        return "tools" if any(k in ql for k in action_keywords) else "rag"

    def chain(inputs):
        # your router logic
        if isinstance(inputs, dict) and inputs.get("intent") is not None:
            formatted = format_from_intent(inputs)
            user_msg = {"question": formatted or f"INTENT={inputs.get('intent')} SLOTS={inputs.get('slots')}"}
            raw = executor.invoke({"input": user_msg["question"]})["output"]
            return summarize_tool_output(raw, user_msg["question"])
        else:
            q = inputs["question"] if isinstance(inputs, dict) else str(inputs)
            if router(q) == "rag":
                return rag_only.invoke({"question": q})
            raw = executor.invoke({"input": q})["output"]
            return summarize_tool_output(raw, q)

    # wrap in RunnableLambda so LangServe can serve it
    return RunnableLambda(chain)
