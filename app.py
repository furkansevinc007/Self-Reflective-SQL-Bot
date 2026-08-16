import os
import re
import streamlit as st
from typing import TypedDict, Literal
from dotenv import load_dotenv

# API key'i .env dosyasından okur
load_dotenv()

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

# --- 1. ARAYÜZ YAPILANDIRMASI ---
st.set_page_config(page_title="Kurumsal Veri Asistanı", layout="wide")

if not os.getenv("OPENAI_API_KEY"):
    st.error("Lütfen .env dosyasına OPENAI_API_KEY bilginizi ekleyin.")
    st.stop()

# Dosyadan şemayı oku
try:
    with open("schema.sql", "r", encoding="utf-8") as f:
        SABIT_SEMA = f.read()
except FileNotFoundError:
    st.error("schema.sql dosyası bulunamadı! Lütfen app.py ile aynı klasörde oluşturun.")
    st.stop()

# --- 2. MODELLER VE STATE ---
writer_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0, max_tokens=1024)
critic_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0, max_tokens=512)


class AgentState(TypedDict):
    task: str
    draft: str
    critique: str
    verdict: str
    revision: int
    max_revisions: int


# --- 3. DÜĞÜMLER VE YÖNLENDİRİCİ ---
def generator_node(state: AgentState) -> dict:
    system = SystemMessage(content=(
        "You are a precise expert SQL Developer. Answer the task directly by writing a highly optimized, "
        "strictly correct SQL query. Output ONLY the raw SQL code. Do not include formatting like ```sql."
    ))

    if not state.get("critique"):
        human = HumanMessage(content=f"TASK:\n{state['task']}")
    else:
        human = HumanMessage(content=(
            f"TASK:\n{state['task']}\n\n"
            f"YOUR PREVIOUS ATTEMPT:\n{state['draft']}\n\n"
            f"EDITOR'S FEEDBACK:\n{state['critique']}\n\n"
            "Rewrite the query so that EVERY point of feedback is resolved. "
            "Output the full improved SQL query only."
        ))

    response = writer_llm.invoke([system, human])
    clean_sql = response.content.replace("```sql", "").replace("```", "").strip()

    return {"draft": clean_sql, "revision": state["revision"] + 1}


CRITIC_SYSTEM = SystemMessage(content=(
    "You are a demanding Senior Database Administrator grading a junior's SQL query. "
    "Judge on: syntax correctness, logic, and exact match to the task. "
    "Respond in EXACTLY this format and nothing else:\n"
    "VERDICT: PASS or FAIL\n"
    "FEEDBACK: <if FAIL, a numbered list of specific fixes. If PASS, write 'None.'>"
))


def reflector_node(state: AgentState) -> dict:
    human = HumanMessage(content=(
        f"TASK GIVEN:\n{state['task']}\n\n"
        f"DRAFT TO GRADE:\n{state['draft']}"
    ))
    raw = critic_llm.invoke([CRITIC_SYSTEM, human]).content

    verdict_match = re.search(r"VERDICT:\s*(PASS|FAIL)", raw, re.IGNORECASE)
    feedback_match = re.search(r"FEEDBACK:\s*(.*)", raw, re.IGNORECASE | re.DOTALL)

    verdict = verdict_match.group(1).upper() if verdict_match else "FAIL"
    feedback = feedback_match.group(1).strip() if feedback_match else raw.strip()

    return {"verdict": verdict, "critique": feedback}


def should_continue(state: AgentState) -> Literal["generator", "__end__"]:
    if state["verdict"] == "PASS" or state["revision"] >= state["max_revisions"]:
        return END
    return "generator"


builder = StateGraph(AgentState)
builder.add_node("generator", generator_node)
builder.add_node("reflector", reflector_node)
builder.add_edge(START, "generator")
builder.add_edge("generator", "reflector")
builder.add_conditional_edges("reflector", should_continue, {"generator": "generator", END: END})
graph = builder.compile()

# --- 4. GÖRSELE UYGUN STREAMLIT ARAYÜZÜ ---

# Sol Menü (Kullanıcı Dostu Bilgi Paneli)
with st.sidebar:
    st.markdown("### 🗄️ Veri Kaynaklarınız")
    st.markdown("---")
    st.info(
        "Asistan, aşağıdaki kurumsal veri tablolarına tam erişime sahiptir. Sorularınızı bu verilere göre şekillendirebilirsiniz:")

    st.markdown("""
    **👥 Çalışanlar**
    *Personel adları, maaşlar ve işe giriş tarihleri.*

    **🏢 Departmanlar**
    *Departman isimleri ve bütçeleri.*

    **🤝 Müşteriler**
    *Müşteri firma adları, bulundukları şehirler ve segmentleri.*

    **📈 Satışlar**
    *Kim, kime, ne zaman, ne kadarlık satış yaptı.*
    """)

# Ana Ekran
st.title("Kurumsal Veri Asistanı")
st.markdown(
    "Satış verilerinizden IK politikalarınıza kadar tüm kurumsal bilginize saniyeler içinde ulaşın. Asistan, karmaşık sorularınızda veritabanınızı tarayarak en doğru SQL cevabını sunar ve hataları kendi kendine düzeltir.")

# Sohbet Girdisi
user_query = st.chat_input("Örn: En çok satış yapan 3 çalışanın adını ve satış tutarını getir...")

if user_query:
    with st.chat_message("user"):
        st.write(user_query)

    with st.chat_message("assistant"):
        with st.spinner("Veritabanı yapısı analiz ediliyor ve güvenli sorgu üretiliyor..."):

            # Arka plandaki şema ile kullanıcının sorusu birleştiriliyor
            combined_task = f"SCHEMA:\n{SABIT_SEMA}\n\nUSER REQUEST:\n{user_query}"

            initial_state: AgentState = {
                "task": combined_task,
                "draft": "",
                "critique": "",
                "verdict": "",
                "revision": 0,
                "max_revisions": 3,
            }

            final_state = graph.invoke(initial_state, config={"recursion_limit": 10})

        # Sonuç Ekranı
        st.code(final_state["draft"], language="sql")

        if final_state['verdict'] == "PASS":
            st.caption(f"✅ Sistem Onayı: Sorgu başarıyla doğrulandı. (Deneme: {final_state['revision']})")
        else:
            st.caption("⚠️ Maksimum düzeltme sınırına ulaşıldı.")
            with st.expander("Sistem Geri Bildirimi"):
                st.write(final_state["critique"])