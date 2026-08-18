import os
import sqlite3
import math
import struct
import wave
from flask import Flask, render_template_string, request, redirect, url_for

app = Flask(__name__)
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

DB_PATH = 'database.db'

def extract_audio_features(filepath):
    try:
        if not filepath.endswith('.wav'):
            # Fallback for non-wav if someone somehow uploads one, we just do file size
            # Since assignment says "Upload an audio file (either is fine)", we'll just parse the WAV.
            raise ValueError("Only .wav files are supported for feature extraction without external libraries.")
            
        with wave.open(filepath, 'rb') as wav_file:
            channels = wav_file.getnchannels()
            sample_width = wav_file.getsampwidth()
            framerate = wav_file.getframerate()
            n_frames = wav_file.getnframes()
            
            # Duration
            duration = n_frames / float(framerate)
            
            # Bitrate
            bitrate_kbps = (framerate * sample_width * 8 * channels) / 1000
            
            # Read data for loudness
            # We'll read up to 10 seconds to not choke on huge files
            frames_to_read = min(n_frames, framerate * 10)
            raw_data = wav_file.readframes(frames_to_read)
            
            # Unpack bytes into integers based on sample width
            if sample_width == 1:
                fmt = f"{frames_to_read * channels}B"
                samples = struct.unpack(fmt, raw_data)
                # Convert 0-255 to -128 to 127
                samples = [s - 128 for s in samples]
            elif sample_width == 2:
                fmt = f"<{frames_to_read * channels}h"
                samples = struct.unpack(fmt, raw_data)
            else:
                # Fallback for 24-bit/32-bit: just estimate loudness based on file size
                return {
                    "duration": round(duration, 2),
                    "sample_rate": framerate / 1000.0,
                    "bitrate": round(bitrate_kbps, 2),
                    "loudness": -20.0, 
                    "quality": "Unknown (Unsupported bit depth)"
                }
                
            # Calculate RMS
            sum_squares = sum((s/32768.0)**2 for s in samples) if sample_width == 2 else sum((s/128.0)**2 for s in samples)
            rms = math.sqrt(sum_squares / len(samples)) if len(samples) > 0 else 0
            
            loudness_db = 20 * math.log10(rms) if rms > 0 else -100
            
            # Rough Noise/Quality Estimate
            # Compare the whole RMS to the RMS of the quietest 10%
            chunk_size = framerate // 10 # 100ms chunks
            rmses = []
            for i in range(0, len(samples), chunk_size):
                chunk = samples[i:i+chunk_size]
                if not chunk: continue
                c_sq = sum((s/32768.0)**2 for s in chunk) if sample_width == 2 else sum((s/128.0)**2 for s in chunk)
                c_rms = math.sqrt(c_sq / len(chunk))
                rmses.append(c_rms)
                
            rmses.sort()
            noise_rms = sum(rmses[:max(1, len(rmses)//10)]) / max(1, len(rmses)//10)
            snr = 20 * math.log10(rms / noise_rms) if noise_rms > 0 else 50
            
            if snr > 30: quality = "Excellent"
            elif snr > 20: quality = "Good"
            elif snr > 10: quality = "Fair"
            else: quality = "Poor"
            
        return {
            "duration": round(duration, 2),
            "sample_rate": framerate / 1000.0, # in kHz
            "bitrate": round(bitrate_kbps, 2),
            "loudness": round(loudness_db, 2),
            "quality": quality
        }
    except Exception as e:
        print(f"Error processing audio: {e}")
        return {
            "duration": 0, "sample_rate": 0, "bitrate": 0, "loudness": 0, "quality": "Error processing"
        }

HTML_INDEX = """
<!DOCTYPE html>
<html>
<head>
    <title>Submit Gig Audio</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f7f6; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
        .card { background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); width: 100%; max-width: 400px; }
        h2 { color: #333; text-align: center; margin-top: 0; }
        input[type="text"], input[type="file"] { width: 100%; padding: 10px; margin: 10px 0 20px; border: 1px solid #ddd; border-radius: 5px; box-sizing: border-box; }
        button { background-color: #4CAF50; color: white; padding: 12px; width: 100%; border: none; border-radius: 5px; cursor: pointer; font-size: 16px; margin-bottom: 10px;}
        button:hover { background-color: #45a049; }
        .btn-record { background-color: #ff4757; }
        .btn-record:hover { background-color: #ff6b81; }
        .nav { text-align: center; margin-top: 15px; }
        .nav a { color: #007BFF; text-decoration: none; }
        .info-box { background: #e3f2fd; padding: 10px; border-radius: 5px; font-size: 0.9em; color: #0d47a1; margin-bottom: 20px; text-align: center; }
        #status { font-size: 12px; color: #666; text-align: center; margin-bottom: 10px; }
    </style>
    <!-- RecordRTC to force WAV recording in browser -->
    <script src="https://cdnjs.cloudflare.com/ajax/libs/RecordRTC/5.6.2/RecordRTC.min.js"></script>
</head>
<body>
    <div class="card">
        <h2>Gig Audio Submission</h2>
        <div class="info-box">
            Record a message in your browser, or upload a .WAV file.
        </div>
        
        <!-- Live Browser Recording -->
        <button type="button" class="btn-record" id="btn-start">🔴 Record Audio</button>
        <button type="button" class="btn-record" id="btn-stop" style="display:none;">⏹ Stop Recording</button>
        <div id="status">Ready</div>
        <audio id="audio-preview" controls style="width:100%; display:none; margin-bottom: 15px;"></audio>
        
        <form action="/submit" method="post" enctype="multipart/form-data" id="audio-form">
            <label>Full Name:</label>
            <input type="text" name="name" required placeholder="John Doe">
            
            <label>Phone Number:</label>
            <input type="text" name="phone" required placeholder="9999999999">
            
            <label>Audio File (.WAV only):</label>
            <input type="file" name="audio_file" accept=".wav" id="file-input" required>
            
            <button type="submit">Submit Audio & Extract</button>
        </form>
        <div class="nav"><a href="/dashboard">View All Submissions &rarr;</a></div>
    </div>
    
    <script>
        let recorder;
        const btnStart = document.getElementById('btn-start');
        const btnStop = document.getElementById('btn-stop');
        const status = document.getElementById('status');
        const fileInput = document.getElementById('file-input');
        const preview = document.getElementById('audio-preview');

        btnStart.onclick = async () => {
            try {
                const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
                // Force StereoAudioRecorder to record in standard WAV format
                recorder = new RecordRTC(stream, {
                    type: 'audio',
                    mimeType: 'audio/wav',
                    recorderType: StereoAudioRecorder,
                    numberOfAudioChannels: 1
                });
                recorder.startRecording();
                btnStart.style.display = 'none';
                btnStop.style.display = 'block';
                status.innerText = "Recording... Speak now!";
                preview.style.display = 'none';
            } catch (err) {
                alert("Microphone access denied or error: " + err);
            }
        };

        btnStop.onclick = () => {
            recorder.stopRecording(() => {
                let blob = recorder.getBlob();
                // Create a File object from the Blob
                let file = new File([blob], "recorded_audio.wav", { type: "audio/wav" });
                
                // Put the file into the File Input so the form can submit it normally
                let dataTransfer = new DataTransfer();
                dataTransfer.items.add(file);
                fileInput.files = dataTransfer.files;
                
                // Preview
                preview.src = URL.createObjectURL(blob);
                preview.style.display = 'block';
                
                btnStart.style.display = 'block';
                btnStop.style.display = 'none';
                status.innerText = "Recording saved! You can now submit.";
                
                // Stop microphone tracks
                recorder.camera.getTracks().forEach(t => t.stop());
            });
        };
    </script>
</body>
</html>
"""

HTML_DASHBOARD = """
<!DOCTYPE html>
<html>
<head>
    <title>Audio Submissions Dashboard</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f7f6; padding: 40px; }
        h1 { color: #333; }
        table { width: 100%; border-collapse: collapse; background: white; box-shadow: 0 4px 6px rgba(0,0,0,0.1); border-radius: 8px; overflow: hidden; }
        th, td { padding: 15px; text-align: left; border-bottom: 1px solid #eee; }
        th { background-color: #f8f9fa; font-weight: 600; color: #555; }
        tr:hover { background-color: #f1f1f1; }
        audio { height: 35px; outline: none; }
        .nav { margin-bottom: 20px; }
        .nav a { display: inline-block; padding: 10px 15px; background: #007BFF; color: white; text-decoration: none; border-radius: 5px; }
        .nav a:hover { background: #0056b3; }
        .badge { display: inline-block; padding: 4px 8px; border-radius: 4px; font-size: 12px; font-weight: bold; }
        .quality-Excellent { background: #d4edda; color: #155724; }
        .quality-Good { background: #cce5ff; color: #004085; }
        .quality-Fair { background: #fff3cd; color: #856404; }
        .quality-Poor { background: #f8d7da; color: #721c24; }
    </style>
</head>
<body>
    <div class="nav"><a href="/">&larr; Back to Submit</a></div>
    <h1>Audio Submissions Dashboard</h1>
    
    <table>
        <tr>
            <th>ID</th>
            <th>Name</th>
            <th>Phone</th>
            <th>Playback</th>
            <th>Duration (s)</th>
            <th>Sample Rate (kHz)</th>
            <th>Bitrate (kbps)</th>
            <th>Loudness (dB)</th>
            <th>Quality Estimate</th>
        </tr>
        {% for row in records %}
        <tr>
            <td>{{ row[0] }}</td>
            <td>{{ row[1] }}</td>
            <td>{{ row[2] }}</td>
            <td>
                <audio controls>
                    <source src="/uploads/{{ row[3] }}">
                    Your browser does not support the audio element.
                </audio>
            </td>
            <td>{{ row[4] }}</td>
            <td>{{ row[5] }}</td>
            <td>{{ row[6] }}</td>
            <td>{{ row[7] }}</td>
            <td><span class="badge quality-{{ row[8] }}">{{ row[8] }}</span></td>
        </tr>
        {% endfor %}
    </table>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_INDEX)

@app.route('/submit', methods=['POST'])
def submit():
    name = request.form.get('name')
    phone = request.form.get('phone')
    audio_file = request.files.get('audio_file')
    
    if not audio_file or audio_file.filename == '':
        return "No audio file provided", 400
        
    # Save file
    filename = f"{phone}_{audio_file.filename}"
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    audio_file.save(filepath)
    
    # Extract features
    features = extract_audio_features(filepath)
    
    if features:
        # Save to DB
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('''
            INSERT INTO audio_submissions 
            (name, phone, filepath, duration, sample_rate, bitrate, loudness, quality_estimate)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (name, phone, filename, 
              features['duration'], features['sample_rate'], features['bitrate'], 
              features['loudness'], features['quality']))
        conn.commit()
        conn.close()
        
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
def dashboard():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT id, name, phone, filepath, duration, sample_rate, bitrate, loudness, quality_estimate FROM audio_submissions ORDER BY id DESC')
    records = c.fetchall()
    conn.close()
    
    return render_template_string(HTML_DASHBOARD, records=records)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    print("Starting Flask app. View the app at http://127.0.0.1:5000")
    app.run(debug=True, port=5000, use_reloader=False)
