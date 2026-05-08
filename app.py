import os
from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
import firebase_admin
from firebase_admin import credentials, firestore
import google.generativeai as genai
from pypdf import PdfReader
import json
import chromadb
from dotenv import load_dotenv

# =====================================================================
# 1. INITIAL SETUP & ENVIRONMENT VARIABLES
# =====================================================================
load_dotenv()

# Ye 2 line test ke liye add kariye:
print("🔍 API CHECK:", os.getenv("GEMINI_API_KEY"))
print("🔍 FIREBASE CHECK:", "Mila Bhai!" if os.getenv("FIREBASE_PRIVATE_KEY") else "Nahi Mila :(")
app = Flask(__name__)
# Deployment ke waqt '*' hata kar apni website (gangamemorial.com) ka link daal dijiyega
CORS(app, resources={r"/api/*": {"origins": "*"}}) 

# =====================================================================
# 2. FIREBASE SETUP (Secure via .env)
# =====================================================================
firebase_config = {
    "type": "service_account",
    "project_id": os.getenv("FIREBASE_PROJECT_ID"),
    "private_key_id": os.getenv("FIREBASE_PRIVATE_KEY_ID"),
    "private_key": os.getenv("FIREBASE_PRIVATE_KEY").replace('\\n', '\n') if os.getenv("FIREBASE_PRIVATE_KEY") else None,
    "client_email": os.getenv("FIREBASE_CLIENT_EMAIL"),
    "client_id": os.getenv("FIREBASE_CLIENT_ID"),
    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
    "token_uri": "https://oauth2.googleapis.com/token",
    "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
    "client_x509_cert_url": f"https://www.googleapis.com/robot/v1/metadata/x509/{os.getenv('FIREBASE_CLIENT_EMAIL')}"
}

if not firebase_admin._apps:
    cred = credentials.Certificate(firebase_config)
    firebase_admin.initialize_app(cred)

db = firestore.client()
print("🔥 Firebase Connected securely via .env!")

# =====================================================================
# 3. SECURE ADMINS & GEMINI API SETUP
# =====================================================================
ADMIN_UPLOAD_PASSWORD = os.getenv("ADMIN_PASSWORD")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# .env se admin numbers nikalna aur list banana
admin_numbers_str = os.getenv("AUTHORIZED_ADMINS", "")
if admin_numbers_str:
    AUTHORIZED_ADMINS = admin_numbers_str.split(",")
else:
    AUTHORIZED_ADMINS = []
print(f"🔒 Secure Admins Loaded: {AUTHORIZED_ADMINS}")

# Gemini API Check aur Connect
if not GEMINI_API_KEY:
    print("🚨 ERROR: API Key nahi mili! Check kariye ki .env file sahi se bani hai ya nahi.")
else:
    genai.configure(api_key=GEMINI_API_KEY)
    print("✅ API Key successfully loaded from .env!")

# AI Model Setup
sahi_model = "gemini-1.5-flash"
model = genai.GenerativeModel(model_name=sahi_model)
print(f"✅ AI Model Connected: {sahi_model}")

# =====================================================================
# 4. LOAD SYSTEM PROMPT
# =====================================================================
try:
    with open('prompts/system_prompt.txt', 'r', encoding='utf-8') as f:
        SYSTEM_PROMPT = f.read()
except FileNotFoundError:
    SYSTEM_PROMPT = "You are a helpful AI assistant."
    print("⚠️ Warning: system_prompt.txt file nahi mili, default prompt use kar rahe hain.")

# Iske aage aapka Vector Database (ChromaDB) aur baaki Routes ka code aayega...

# =====================================================================
# 🗄️ VECTOR DATABASE SETUP (ChromaDB)
# =====================================================================
# ... (iske aage ka aapka baaki code waise hi rahega)

# =====================================================================
# 🗄️ VECTOR DATABASE SETUP (ChromaDB)
# =====================================================================
chroma_client = chromadb.PersistentClient(path="./nba_vector_db")
nba_collection = chroma_client.get_or_create_collection(name="nba_documents")

def save_to_vector_db(pdf_path, text, tags):
    print("⏳ Data ko database mein save kar rahe hain...")
    doc_id = pdf_path.split("\\")[-1].split("/")[-1]
    
    try:
        nba_collection.add(
            documents=[text],      
            metadatas=[tags],      
            ids=[doc_id]           
        )
        print(f"📦 SUCCESS! '{doc_id}' database mein hamesha ke liye save ho gaya!")
    except Exception as e:
        print("❌ Database mein save karne mein error aaya:", e)

# =====================================================================
# 🚀 AI AUTO-TAGGING FUNCTION
# =====================================================================
def auto_tag_document(pdf_path):
    print(f"\n📄 AI PDF padhna shuru kar raha hai: {pdf_path}")
    try:
        reader = PdfReader(pdf_path)
        text = ""
        pages_to_read = min(2, len(reader.pages)) 
        for i in range(pages_to_read):
            text += reader.pages[i].extract_text()
            
        prompt = f"""
        Tum ek expert Data Classifier ho. Niche diye gaye PDF text ko padho aur batao ki ye document kis baare mein hai.
        Mujhe sirf ek JSON object do jisme ye 3 details hon:
        1. "Department": (e.g., Civil, Mechanical, CSE, Electrical, All, ya Unknown)
        2. "Year": (e.g., 2022, 2023, 2025, ya Unknown)
        3. "Doc_Type": (e.g., Mentor-Mentee, SAR Report, Lab Manual, Syllabus, etc.)
        
        Yahan PDF ka text hai:
        {text}
        
        Strict Rule: Sirf valid JSON format mein reply karo, bina kisi extra text ke.
        """
        
        response = model.generate_content(prompt)
        clean_response = response.text.replace("```json", "").replace("```", "").strip()
        tags = json.loads(clean_response)
        print("✅ AI Ne Ye Tags Banaye Hain:", tags)
        return text, tags

    except Exception as e:
        print("❌ AI Tags samajh nahi paya:", e)
        return text, {"Department": "Unknown", "Year": "Unknown", "Doc_Type": "Unknown"}

# =====================================================================
# 🌐 ADMIN DASHBOARD FRONTEND ROUTE
# =====================================================================
@app.route('/admin')
def admin_page():
    return render_template('admin.html')

# =====================================================================
# 📥 FILE DOWNLOAD ROUTE (Ye route file system se nikal kar dega)
# =====================================================================
@app.route('/api/download/<path:filename>')
def download_file(filename):
    try:
        # nba_docs folder se file ko as an attachment bhejega
        return send_from_directory('nba_docs', filename, as_attachment=True)
    except Exception as e:
        return jsonify({"error": "File server par nahi mili."}), 404

# =====================================================================
# 💬 CHAT TEST FRONTEND ROUTE
# =====================================================================
@app.route('/test-chat')
def test_chat_page():
    return render_template('chat_test.html')

# =====================================================================
# 📂 ADMIN UPLOAD ROUTE (Ye Frontend se file leta hai)
# =====================================================================
# =====================================================================
# 📂 SECURE ADMIN UPLOAD ROUTE (With Passkey & Custom Notes)
# =====================================================================
# =====================================================================
# 📂 SECURE BULK UPLOAD ROUTE (Ek sath kai files ke liye)
# =====================================================================
@app.route('/api/upload', methods=['POST'])
def upload_file():
    print("📥 Secure Bulk Upload request aayi hai!")
    
    # 1. Passkey Check karna
    passkey = request.form.get('passkey')
    if passkey != ADMIN_UPLOAD_PASSWORD:
        return jsonify({"error": "Aap authorized nahi hain. Galat Passkey!"}), 401

    # 2. Files Check karna (Ab hum 'getlist' use kar rahe hain)
    files = request.files.getlist('files')
    if not files or files[0].filename == '':
        return jsonify({"error": "Koi file nahi mili"}), 400
        
    # 3. Custom Notes
    custom_notes = request.form.get('notes', 'No extra notes')
    
    results = []
    
    # 4. Folder check karna
    if not os.path.exists('nba_docs'):
        os.makedirs('nba_docs')

    # 5. Har file par ek-ek karke AI Magic chalana (Loop)
    for file in files:
        if file.filename:
            filepath = os.path.join('nba_docs', file.filename)
            file.save(filepath)
            print(f"📁 File save ho gayi: {filepath}")
            
            # AI se tags nikalwana
            text, tags = auto_tag_document(filepath)
            tags["Custom_Notes"] = custom_notes
            
            if text:
                save_to_vector_db(filepath, text, tags)
                results.append({"filename": file.filename, "status": "Success", "tags": tags})
            else:
                results.append({"filename": file.filename, "status": "Failed"})
                
    return jsonify({"status": "success", "message": f"Total {len(files)} Files Processed!", "results": results}), 200

# =====================================================================
# EXISTING CHATBOT ROUTES
# =====================================================================
# =====================================================================
# 🤖 SMART CHATBOT ROUTE (With RAG / Database Search)
# =====================================================================
# =====================================================================
# 🔐 VIP SECURITY LIST (Yahan authorized numbers daalein)
# =====================================================================
# .env se admin numbers ki string nikalna (agar na mile toh blank string le lega)
admin_numbers_str = os.getenv("AUTHORIZED_ADMINS", "")

# String ko comma (,) se tod kar wapas Python List mein badalna
if admin_numbers_str:
    AUTHORIZED_ADMINS = admin_numbers_str.split(",")
else:
    AUTHORIZED_ADMINS = []

print(f"🔒 Secure Admins Loaded: {AUTHORIZED_ADMINS}")
ADMIN_UPLOAD_PASSWORD = os.getenv("ADMIN_PASSWORD") # Ye passkey upload karne ke liye chahiye

# =====================================================================
# 🤖 SMART CHATBOT ROUTE (With RAG & Security Check)
# =====================================================================
# =====================================================================
# 🤖 SMART CHATBOT ROUTE (File Finder Version)
# =====================================================================
@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    user_message = data.get('message')
    phone_number = data.get('phone_number', 'unknown') 
    session_id = data.get('session_id', 'default_session')
    
    db.collection('conversations').document(session_id).collection('messages').add({
        'role': 'user',
        'content': user_message,
        'timestamp': firestore.SERVER_TIMESTAMP
    })

    try:
        print(f"\n📞 Number: {phone_number} | 🔍 Sawal: {user_message}")
        context_data = ""

        # 🛑 VIP FILE FINDER 🛑
        # 🛑 VIP MULTI-FILE FINDER 🛑
        if phone_number in AUTHORIZED_ADMINS:
            print("🔓 SECURITY PASSED: Multiple Files dhoondh rahe hain...")
            
            # 1. Check karo ki database mein total kitni files hain
            total_docs = nba_collection.count()
            
            if total_docs > 0:
                # 2. Agar 5 se kam hain, toh maximum utni hi nikalenge
                fetch_count = min(5, total_docs)
                
                search_results = nba_collection.query(
                    query_texts=[user_message],
                    n_results=fetch_count
                )
                
                if search_results and search_results['ids'] and search_results['ids'][0]:
                    found_files = search_results['ids'][0]       
                    found_tags = search_results['metadatas'][0]  
                    found_texts = search_results['documents'][0] 
                    
                    # Saari files ka data AI ke liye prepare karna
                    for i in range(len(found_files)):
                        context_data += f"📄 File Name: {found_files[i]}\n🔖 Tags: {found_tags[i]}\n📜 Context: {found_texts[i][:200]}...\n\n"
                    
                    print(f"📑 Database se {len(found_files)} matching Files mil gayin!")
            else:
                print("⚠️ Database mein abhi koi file nahi hai!")
        
        # 🧠 AI KO NAYA PROMPT BHEJNA (As a File Finder)
        # 🧠 AI KO NAYA PROMPT BHEJNA (File Finder + Download Button)
       # 🧠 AI KO NAYA PROMPT BHEJNA (Smart Filter & Multi-Button Logic)
        if context_data:
            full_message = f"""
            Tum GMCP College ke ek Expert 'Document Finder' (Librarian) ho.
            
            DATABASE NE SYSTEM SE YE FILES NIKAL KAR DI HAIN:
            {context_data}
            
            USER KA SAWAL / DESCRIPTION:
            {user_message}
            
            TUMHARA KAAM (STRICT RULES):
            1. In files ko dhyan se check karo aur dekho ki user ke sawal se kaun-kaun si files *sach mein* match karti hain.
            2. Agar inme se sirf 1 file kaam ki hai, toh **sirf usi 1 file** ki detail do. Jabardasti baaki irrelevant files ko suggest MAT karna.
            3. Agar ek se zyada files sach mein related hain, tabhi un sabki list banana.
            4. Agar koi bhi file match nahi karti, toh saaf bata do ki "Aapke sawal se milti-julti koi exact file vault mein nahi mili."
            5. Jo file(s) sach mein match karein, unki details (Name aur Tags) do aur har ek ke niche ye exact HTML Download Button zaroor lagao:
               <br><a href="/api/download/[FILE_NAME]" target="_blank" style="background-color:#28a745; color:white; padding:8px 12px; text-decoration:none; border-radius:5px; font-weight:bold; display:inline-block; margin-top:5px; margin-bottom:15px;">📥 Download [FILE_NAME]</a>
            
            DHYAN RAHE: [FILE_NAME] ki jagah database se mila asli file ka naam lagana.
            """
        else:
            full_message = f"INSTRUCTIONS FOR YOU: {SYSTEM_PROMPT}\n\nUSER QUESTION:\n{user_message}"
        # AI se jawab mangna
        response = model.generate_content(full_message)
        bot_reply = response.text
        
        db.collection('conversations').document(session_id).collection('messages').add({
            'role': 'assistant',
            'content': bot_reply,
            'timestamp': firestore.SERVER_TIMESTAMP
        })
        
        return jsonify({"reply": bot_reply})
        
    except Exception as e:
        # Ise wapas normal kar dijiye
        return jsonify({"reply": "System busy hai ya limit cross ho gayi hai. Kripya 2 minute baad try karein."}), 500
    
if __name__ == '__main__':
    print("🚀 Starting GMCP Server...")
    app.run(debug=True, port=5001)