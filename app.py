#!/usr/bin/env python3
"""
app.py
=====================
Flask backend for the Valida tu CV web application.
Exposes the web UI and handles PDF analysis using ats_checker_chile.py.
"""

import os
import tempfile
from pathlib import Path
from flask import Flask, request, jsonify, render_template

# Import logic directly from the existing backend script
from ats_checker_chile import run_checks, tokenize_keywords, load_pdf

app = Flask(__name__)

# Configure upload limits (16 MB max)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

@app.route('/')
def index():
    """Serves the main application dashboard."""
    return render_template('index.html')

@app.route('/api/analyze', methods=['POST'])
def analyze():
    """
    Endpoint for uploading a resume PDF and analyzing it.
    Accepts:
      - resume (File, required): PDF resume.
      - job_text (String, optional): Job description for keyword matching.
    Returns JSON report.
    """
    if 'resume' not in request.files:
        return jsonify({"error": "No se subió ningún archivo de CV (resume)."}), 400
    
    file = request.files['resume']
    if file.filename == '':
        return jsonify({"error": "El nombre del archivo está vacío."}), 400
    
    if not file.filename.lower().endswith('.pdf'):
        return jsonify({"error": "El formato del archivo debe ser PDF."}), 400
    
    job_text = request.form.get('job_text', '')
    
    # Generate a unique path in the OS temp directory
    temp_dir = Path(tempfile.gettempdir())
    temp_path = temp_dir / f"cv_check_{os.urandom(8).hex()}.pdf"
    
    try:
        # Save the uploaded file to the temporary location
        file.save(str(temp_path))
        
        # 1. Run the official ATS checks
        report = run_checks(temp_path, job_text)
        result = report.to_dict()
        
        # 2. Add structural keywords data for the web UI if job description was provided
        if job_text.strip():
            pages_text, _ = load_pdf(temp_path)
            full_text = "\n".join(pages_text)
            
            # Tokenize using the functions from the backend script
            resume_kw = tokenize_keywords(full_text)
            job_kw = tokenize_keywords(job_text)
            
            # Get the top 30 terms from job offer
            top_job_terms = [w for w, _ in job_kw.most_common(30)]
            matched = [w for w in top_job_terms if w in resume_kw]
            missing = [w for w in top_job_terms if w not in resume_kw]
            
            result["keywords"] = {
                "matched": matched,
                "missing": missing
            }
            
        result["filename"] = file.filename
        return jsonify(result)
        
    except Exception as e:
        app.logger.error(f"Error processing CV analysis: {e}", exc_info=True)
        return jsonify({"error": f"Error interno al procesar el currículum: {str(e)}"}), 500
        
    finally:
        # Ensure temporary file is cleaned up, even in case of exceptions
        if temp_path.exists():
            try:
                os.remove(temp_path)
            except Exception as e:
                app.logger.warning(f"Could not delete temp file {temp_path}: {e}")

if __name__ == '__main__':
    # Run locally on port 5000
    print("Iniciando servidor de Valida tu CV...")
    print("Accede a: http://127.0.0.1:5000")
    app.run(debug=True, host='127.0.0.1', port=5000)
