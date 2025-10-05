# Import the necessary libraries
import streamlit as st  # For creating the web app interface
from google import genai  # For interacting with the Google Gemini API

# Tambahan import ringan untuk preview gambar & OCR jika tersedia
try:
    from PIL import Image
except Exception:
    Image = None
try:
    import pytesseract
except Exception:
    pytesseract = None

# --- 1. Page Configuration and Title ---
# Ubah UI ke tema pregnancy yang ramah
st.set_page_config(page_title="Pregnancy Companion", page_icon="🤰", layout="centered")
st.title("🤰 Pregnancy Companion")
st.caption("Asisten cepat untuk ibu hamil — unggah gambar label gizi/komposisi untuk pemeriksaan singkat.")
st.markdown("<div style='color:#6b7280'>Jawaban singkat, aman, dan mudah dipahami. Saya bukan pengganti dokter.</div>", unsafe_allow_html=True)

# --- 2. Sidebar for Settings ---

# Create a sidebar section for app settings using 'with st.sidebar:'
with st.sidebar:
    # Add a subheader to organize the settings
    st.subheader("Settings")
    
    # Create a text input field for the Google AI API Key.
    # 'type="password"' hides the key as the user types it.
    google_api_key = st.text_input("Google AI API Key", type="password")
    
    # Create a button to reset the conversation.
    # 'help' provides a tooltip that appears when hovering over the button.
    reset_button = st.button("Reset Conversation", help="Clear all messages and start fresh")

# --- 3. API Key and Client Initialization ---

# Check if the user has provided an API key.
# If not, display an informational message and stop the app from running further.
if not google_api_key:
    st.info("Please add your Google AI API key in the sidebar to start chatting.", icon="🗝️")
    st.stop()

# This block of code handles the creation of the Gemini API client.
# It's designed to be efficient: it only creates a new client if one doesn't exist
# or if the user has changed the API key in the sidebar.

# We use `st.session_state` which is Streamlit's way of "remembering" variables
# between user interactions (like sending a message or clicking a button).

# Condition 1: "genai_client" not in st.session_state
# Checks if we have *never* created the client before.
#
# Condition 2: getattr(st.session_state, "_last_key", None) != google_api_key
# This is a safe way to check if the current API key is different from the last one we used.
# `getattr(object, 'attribute_name', default_value)` tries to get an attribute from an object.
# If the attribute doesn't exist, it returns the default value (in this case, `None`).
# So, it checks: "Is the key stored in memory different from the one in the input box?"
if ("genai_client" not in st.session_state) or (getattr(st.session_state, "_last_key", None) != google_api_key):
    try:
        # If the conditions are met, create a new client.
        st.session_state.genai_client = genai.Client(api_key=google_api_key)
        # Store the new key in session state to compare against later.
        st.session_state._last_key = google_api_key
        # Since the key changed, we must clear the old chat and message history.
        # .pop() safely removes an item from session_state.
        st.session_state.pop("chat", None)
        st.session_state.pop("messages", None)
    except Exception as e:
        # If the key is invalid, show an error and stop.
        st.error(f"Invalid API Key: {e}")
        st.stop()


# --- 4. Chat History Management ---

# Initialize the chat session if it doesn't already exist in memory.
if "chat" not in st.session_state:
    # Create a new chat instance using the 'gemini-2.5-flash' model.
    st.session_state.chat = st.session_state.genai_client.chats.create(model="gemini-2.5-flash")

# Initialize the message history (as a list) if it doesn't exist.
if "messages" not in st.session_state:
    st.session_state.messages = []

# Handle the reset button click.
if reset_button:
    # If the reset button is clicked, clear the chat object and message history from memory.
    st.session_state.pop("chat", None)
    st.session_state.pop("messages", None)
    # st.rerun() tells Streamlit to refresh the page from the top.
    st.rerun()

# --- 5. Display Past Messages ---
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ------------------ Tambahan: Analisis gambar label gizi (minimal, cepat) ------------------
st.markdown("### Periksa label gizi / komposisi (cepat)")
st.markdown("Unggah foto label produk. Jika OCR tersedia hasil akan terisi otomatis; bila tidak, tempel atau pilih bahan secara manual.")

img = st.file_uploader("Unggah gambar label (jpg/png)", type=["png", "jpg", "jpeg"], key="label_img")
if img:
    try:
        if Image:
            preview = Image.open(img)
            st.image(preview, use_container_width=True, caption="Pratinjau label")
        else:
            st.write("Preview tidak tersedia (Pillow tidak terpasang).")
    except Exception:
        st.write("Gagal menampilkan preview.")

    # Bila pytesseract tersedia, tawarkan scan cepat (user bisa sunting hasil)
    ocr_text_prefill = ""
    if pytesseract and Image:
        try:
            pil = Image.open(img).convert("RGB")
            ocr_text_prefill = pytesseract.image_to_string(pil, lang="eng+ind")
            st.info("OCR tersedia — periksa/ubah teks hasil otomatis sebelum analisis.")
        except Exception:
            ocr_text_prefill = ""
            st.info("OCR gagal; gunakan input manual atau centang bahan.")
    else:
        st.info("OCR tidak tersedia di lingkungan ini — gunakan input manual atau centang bahan.")

    # area teks editable (populated oleh OCR jika ada)
    label_text = st.text_area("Teks label (sunting atau tempel jika OCR tidak otomatis):", value=ocr_text_prefill, height=180, key="label_text")

    # pilihan cepat bahan/indikator sebagai bantuan (user centang sesuai label)
    st.markdown("Atau pilih indikator yang terlihat (opsional):")
    options = st.multiselect(
        "Indikator/Bahan",
        [
            "Alkohol", "Kafein / Kopi", "Ikan (potensi merkuri)", "Hati / Liver",
            "Keju mentah", "Telur mentah", "Makanan laut mentah", "Gula tinggi",
            "Garam tinggi / Sodium", "Protein", "Asam folat", "Zat besi", "Kalsium", "Serat", "Buah/Sayur"
        ],
        key="label_opts"
    )

    # fungsi analisis lokal sederhana (rule-based, cepat)
    def analyze_quick(text: str, picks: list):
        t = (text or "") .lower()
        picks_l = [p.lower() for p in picks]
        avoid, caution, good = [], [], []
        if "alkohol" in t or any("alkohol" in p for p in picks_l) or any("alcohol" in p for p in picks_l):
            avoid.append("Alkohol")
        if "hati" in t or any("hati" in p for p in picks_l) or any("liver" in p for p in picks_l):
            avoid.append("Hati / produk hati")
        if "telur mentah" in t or "raw egg" in t or any("telur" in p and "mentah" in p for p in picks_l):
            avoid.append("Telur mentah")
        if "keju" in t and "pasteur" not in t or any("keju mentah" in p for p in picks_l):
            avoid.append("Keju mentah / tidak dipasteurisasi")
        if any(k in t for k in ["tuna","hiu","shark","swordfish","merkuri"]) or any("ikan" in p and ("tuna" in p or "hiu" in p or "merkuri" in p) for p in picks_l):
            caution.append("Ikan berpotensi merkuri — batasi")
        if "kafein" in t or any("kafein" in p or "kopi" in p or "tea" in p for p in picks_l):
            caution.append("Kafein — batasi konsumsi harian")
        if "gula" in t or any("gula" in p for p in picks_l):
            caution.append("Gula tinggi")
        if "garam" in t or "sodium" in t or any("garam" in p or "sodium" in p for p in picks_l):
            caution.append("Garam tinggi / natrium")
        if any(k in t for k in ["protein","iron","zat besi","kalsium","folate","asam folat","buah","sayur","fiber","serat"]) or any("protein" in p or "zat besi" in p or "kalsium" in p or "asam folat" in p for p in picks_l):
            good.append("Mengandung nutrisi penting (protein/iron/kalsium/folat/serat/buah-sayur)")

        if avoid:
            severity = "Hindari"
        elif caution:
            severity = "Hati-hati"
        else:
            severity = "Kemungkinan aman"

        recs = []
        if severity == "Hindari":
            recs.append("Hentikan atau hindari produk ini selama kehamilan.")
        elif severity == "Hati-hati":
            recs.append("Batasi konsumsi; konsultasikan jika memiliki kondisi khusus.")
        else:
            recs.append("Konsumsi wajar sebagai bagian diet seimbang.")

        recs.append("Jika ragu, konsultasikan dengan dokter, bidan, atau ahli gizi klinis.")
        sources = [
            "NHS: https://www.nhs.uk/pregnancy/",
            "WHO: https://www.who.int/health-topics/pregnancy",
            "ACOG: https://www.acog.org/womens-health"
        ]
        return {"severity": severity, "avoid": avoid, "caution": caution, "good": good, "recs": recs, "sources": sources}

    if st.button("Analisis cepat label"):
        res = analyze_quick(label_text, options)
        # tampilkan hasil ringkas sebagai pesan assistant dan simpan ke riwayat
        lines = [f"**Kesimpulan: {res['severity']}**"]
        if res["avoid"]:
            lines.append("Hindari:\n- " + "\n- ".join(res["avoid"]))
        if res["caution"]:
            lines.append("Hati-hati / Batasi:\n- " + "\n- ".join(res["caution"]))
        if res["good"]:
            lines.append("Sinyal positif:\n- " + "\n- ".join(res["good"]))
        lines.append("\nRekomendasi:\n- " + "\n- ".join(res["recs"]))
        lines.append("\nSumber:\n- " + "\n- ".join(res["sources"]))
        summary = "\n\n".join(lines)
        with st.chat_message("assistant"):
            st.markdown(summary)
        st.session_state.messages.append({"role": "assistant", "content": summary})
# ------------------------------------------------------------------------------

# --- 6. Handle User Input and API Communication ---
prompt = st.chat_input("Type your message here...")

# Check if the user has entered a message.
if prompt:
    # 1. Add the user's message to our message history list.
    st.session_state.messages.append({"role": "user", "content": prompt})
    # 2. Display the user's message on the screen immediately for a responsive feel.
    with st.chat_message("user"):
        st.markdown(prompt)

    # 3. Get the assistant's response.
    try:
        response = st.session_state.chat.send_message(prompt)
        if hasattr(response, "text"):
            answer = response.text
        else:
            answer = str(response)
    except Exception as e:
        answer = f"An error occurred: {e}"

    # 4. Display the assistant's response.
    with st.chat_message("assistant"):
        st.markdown(answer)
    # 5. Add the assistant's response to the message history list.
    st.session_state.messages.append({"role": "assistant", "content": answer})