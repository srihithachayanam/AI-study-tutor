from flask import Flask, request, jsonify, render_template
import re
import json
import numpy as np
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from groq import Groq

app = Flask(__name__)

# Initialize Groq Client
client = Groq(api_key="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")

project_data = {
    "text": "",
    "keywords": [],
    "difficulty": 1,
    "current_question": None
}

def clean_text(text):
    text = text.lower() 
    text = re.sub(r'\s+', ' ', text) 
    return text

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    
    file = request.files['file']
    reader = PdfReader(file)
    raw_text = ""
    for page in reader.pages:
        raw_text += (page.extract_text() or "")
    
    project_data["text"] = clean_text(raw_text)
    
    vectorizer = TfidfVectorizer(stop_words='english', max_features=10)
    vectorizer.fit_transform([project_data["text"]])
    project_data["keywords"] = vectorizer.get_feature_names_out().tolist()
    
    return jsonify({"status": "Success", "keywords": project_data["keywords"]})

@app.route('/api/summarize', methods=['GET'])
def summarize():
    text = project_data["text"]
    sentences = re.split(r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?)\s', text)
    if len(sentences) <= 3:
        summary = text
    else:
        vectorizer = TfidfVectorizer(stop_words='english')
        tfidf_matrix = vectorizer.fit_transform(sentences)
        centroid = np.asarray(tfidf_matrix.mean(axis=0))
        similarities = cosine_similarity(tfidf_matrix, centroid).flatten()
        top_indices = similarities.argsort()[-3:][::-1]
        top_indices.sort()
        summary = " ".join([sentences[i] for i in top_indices])
    
    return jsonify({"summary": summary})

@app.route('/api/chat', methods=['POST'])
def chat_tutor():
    user_msg = request.json.get("message")
    context = project_data["text"][:3000] 
    prompt = f"Notes: {context}\n\nStudent Doubt: {user_msg}\n\nAnswer concisely based on the notes."
    
    completion = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7
    )
    return jsonify({"response": completion.choices[0].message.content})

@app.route('/api/question', methods=['GET'])
def get_adaptive_question():
    diff_map = {1: "easy", 2: "medium", 3: "hard"}
    current_diff = diff_map[project_data["difficulty"]]
    
    prompt = f"Notes: {project_data['text'][:2000]}\nGenerate ONE {current_diff} question. Return ONLY JSON: {{\"question\": \"...\", \"correct_concept\": \"...\"}}"
    
    completion = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"}
    )
    return completion.choices[0].message.content

@app.route('/api/evaluate', methods=['POST'])
def evaluate():
    data = request.json
    student_ans = data.get("answer", "").lower().strip()
    correct_ans = data.get("correct_concept", "").lower().strip()

    # Lenient matching: Check if the key concept is inside the student's answer
    if correct_ans in student_ans or len(set(student_ans.split()) & set(correct_ans.split())) > 0:
        project_data["difficulty"] = min(3, project_data["difficulty"] + 1)
        feedback = f"Correct! The answer was {correct_ans}."
        score = 1.0
    else:
        project_data["difficulty"] = max(1, project_data["difficulty"] - 1)
        feedback = f"Incorrect. The key concept was {correct_ans}."
        score = 0.0

    return jsonify({"score": score, "feedback": feedback})

@app.route('/api/flashcards', methods=['GET'])
def get_flashcards():
    if not project_data["keywords"]:
        return jsonify({"error": "No keywords found. Upload notes first."})
    
    flashcards = []
    # We send the keywords and a slice of the text to Groq 
    # to generate real definitions instead of just snippets.
    keywords_str = ", ".join(project_data["keywords"])
    context = project_data["text"][:3000] # Limit context for speed

    prompt = f"""
    Notes: {context}
    
    For each of the following keywords, provide a one-sentence explanation based ONLY on the notes provided.
    Keywords: {keywords_str}
    
    RETURN ONLY A JSON ARRAY OF OBJECTS:
    [
        {{"front": "keyword1", "back": "explanation1"}},
        {{"front": "keyword2", "back": "explanation2"}}
    ]
    """

    try:
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )
        # The AI returns a JSON object, we ensure it's a list for the frontend
        response_data = json.loads(completion.choices[0].message.content)
        
        # Handle cases where AI might wrap the list in a key like "flashcards"
        if isinstance(response_data, dict):
            flashcards = list(response_data.values())[0] if response_data.values() else []
        else:
            flashcards = response_data

    except Exception as e:
        print(f"Error generating flashcards: {e}")
        # Fallback to the snippet method if the API fails
        for word in project_data["keywords"]:
            flashcards.append({
                "front": word.upper(),
                "back": f"Definition for {word} based on your study notes."
            })

    return jsonify(flashcards)

if __name__ == '__main__':
    app.run(debug=True)
# from flask import Flask, request, jsonify, render_template
# import os
# import re
# import json
# import numpy as np
# from pypdf import PdfReader
# from sklearn.feature_extraction.text import TfidfVectorizer
# from sklearn.metrics.pairwise import cosine_similarity
# from groq import Groq

# app = Flask(__name__)

# # Initialize Groq Client
# # Get your key from https://console.groq.com/
# client = Groq(api_key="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")

# # In-memory storage for the session
# project_data = {
#     "text": "",
#     "keywords": [],
#     "difficulty": 1,  # 1: Easy, 2: Medium, 3: Hard
#     "current_question": None
# }

# # --- STAGE 1 & 2: EXTRACTION & PREPROCESSING ---
# def clean_text(text):
#     text = text.lower() 
#     text = re.sub(r'\s+', ' ', text) 
#     return text

# @app.route('/')
# def index():
#     return render_template('index.html')

# @app.route('/api/upload', methods=['POST'])
# def upload():
#     if 'file' not in request.files:
#         return jsonify({"error": "No file uploaded"}), 400
    
#     file = request.files['file']
#     reader = PdfReader(file)
#     raw_text = ""
#     for page in reader.pages:
#         raw_text += page.extract_text()
    
#     project_data["text"] = clean_text(raw_text)
    
#     # STAGE 4: Keyword Extraction using TF-IDF
#     vectorizer = TfidfVectorizer(stop_words='english', max_features=10)
#     vectorizer.fit_transform([project_data["text"]])
#     project_data["keywords"] = vectorizer.get_feature_names_out().tolist()
    
#     return jsonify({"status": "Success", "keywords": project_data["keywords"]})

# # --- STAGE 5: EXTRACTIVE SUMMARIZATION ---
# def generate_summary(text, num_sentences=3):
#     sentences = re.split(r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?)\s', text)
#     if len(sentences) <= num_sentences:
#         return text

#     vectorizer = TfidfVectorizer(stop_words='english')
#     tfidf_matrix = vectorizer.fit_transform(sentences)
#     centroid = np.asarray(tfidf_matrix.mean(axis=0))
#     similarities = cosine_similarity(tfidf_matrix, centroid).flatten()
    
#     top_indices = similarities.argsort()[-num_sentences:][::-1]
#     top_indices.sort() 
    
#     return " ".join([sentences[i] for i in top_indices])

# @app.route('/api/summarize', methods=['GET'])
# def summarize():
#     summary = generate_summary(project_data["text"])
#     return jsonify({"summary": summary})

# # --- STAGE 7: DOUBT CLEARING (GROQ) ---
# @app.route('/api/chat', methods=['POST'])
# def chat_tutor():
#     user_msg = request.json.get("message")
#     context = project_data["text"][:3000] 
    
#     prompt = f"""
#     You are an AI Study Tutor. Use the following study notes to answer the student's doubt.
    
#     Notes: {context}
    
#     Student: {user_msg}
    
#     Instructions:
#     1. Answer based on the notes.
#     2. If the answer isn't in the notes, say 'I can't find that in your notes, but generally...'
#     3. Keep the tone encouraging and concise.
#     """
    
#     completion = client.chat.completions.create(
#         model="llama3-8b-8192",
#         messages=[{"role": "user", "content": prompt}],
#         temperature=0.7,
#         max_tokens=500
#     )
#     return jsonify({"response": completion.choices[0].message.content})

# # --- STAGE 8 & 9: ADAPTIVE QUIZ & SEMANTIC EVALUATION ---
# @app.route('/api/question', methods=['GET'])
# def get_adaptive_question():
#     diff_map = {1: "easy (definitions)", 2: "medium (conceptual)", 3: "hard (application)"}
#     current_diff = diff_map[project_data["difficulty"]]
    
#     prompt = f"""
#     Based on these notes: {project_data['text'][:2000]}
#     Generate ONE {current_diff} question to test the student.
    
#     RETURN ONLY A JSON OBJECT:
#     {{
#         "question": "text of the question",
#         "correct_concept": "short keyword answer"
#     }}
#     """
    
#     completion = client.chat.completions.create(
#         model="llama3-8b-8192",
#         messages=[{"role": "user", "content": prompt}],
#         response_format={"type": "json_object"}
#     )
    
#     q_data = json.loads(completion.choices[0].message.content)
#     project_data["current_question"] = q_data 
    
#     return jsonify(q_data)

# @app.route('/api/evaluate', methods=['POST'])
# def evaluate():
#     data = request.json
#     student_ans = data.get("answer", "")
#     correct_ans = data.get("correct_concept", "")

#     if not student_ans or not correct_ans:
#         return jsonify({"score": 0, "feedback": "Please provide an answer."})

#     tfidf = TfidfVectorizer().fit_transform([student_ans, correct_ans])
#     score = cosine_similarity(tfidf[0:1], tfidf[1:2])[0][0]

#     if score > 0.6: # Adjusted threshold for student phrasing
#         project_data["difficulty"] = min(3, project_data["difficulty"] + 1)
#         feedback = "Excellent! You understand this well. Moving to a harder question."
#     else:
#         project_data["difficulty"] = max(1, project_data["difficulty"] - 1)
#         feedback = f"Not quite. The expected concept was: {correct_ans}. Let's try an easier one."

#     return jsonify({"score": round(float(score), 2), "feedback": feedback})

# # --- STAGE 10: FLASHCARD GENERATION ---
# @app.route('/api/flashcards', methods=['GET'])
# def get_flashcards():
#     if not project_data["keywords"]:
#         return jsonify({"error": "No keywords found. Upload notes first."})
    
#     flashcards = []
#     for word in project_data["keywords"]:
#         match = re.search(f'([^.]*?{word}[^.]*\.)', project_data["text"], re.IGNORECASE)
#         explanation = match.group(1) if match else "Definition found in notes."
        
#         flashcards.append({
#             "front": f"Explain the concept of '{word}' as per the notes.",
#             "back": explanation.strip()
#         })
#     return jsonify(flashcards)

# if __name__ == '__main__':
#     app.run(debug=True)
