
"""
Application Entry Point:
Take Your Meds - Smart Medication Reminder System
"""

from flask import Flask, render_template_string

app = Flask(__name__)

@app.route("/")
def home():
    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Take Your Meds</title>
        <style>
            body {
                font-family: Arial;
                text-align: center;
                background: #f0f4f8;
                padding: 80px 20px;
            }
            .container {
                background: white;
                padding: 40px;
                border-radius: 15px;
                max-width: 550px;
                margin: auto;
                box-shadow: 0 4px 15px #ccc;
            }
            h1 { color: #2563eb; }
            p { color: #555; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Take Your Meds</h1>
            <h2>Smart Medication Reminder System</h2>
            <p>Your application is successfully deployed!</p>
        </div>
    </body>
    </html>
    """)

if __name__ == "__main__":
    app.run()
