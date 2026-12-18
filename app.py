import json
import os
from flask import Flask, render_template, request
from sender import run_campaign

app = Flask(__name__)
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


@app.route("/", methods=["GET", "POST"])
def index():
    result = None
    if request.method == "POST":
        ads_file = request.files.get("ads_file")
        cookie_raw = request.form.get("cookie", "").strip()
        message_template = request.form.get("message_text", "").strip()
        delay = int(request.form.get("delay", 25) or 25)

        if not ads_file or not cookie_raw or not message_template:
            return render_template("index.html",
                                   result={"error": "Заполни все поля: объявления, Cookie, текст"})

        ads_path = os.path.join(UPLOAD_FOLDER, "ads.json")
        ads_file.save(ads_path)

        try:
            with open(ads_path, "r", encoding="utf-8") as f:
                ads_raw = json.load(f)
            ads = list(ads_raw.values()) if isinstance(ads_raw, dict) else ads_raw
        except Exception as e:
            return render_template("index.html", result={"error": f"Ошибка чтения ads.json: {e}"})

        result = run_campaign(ads, cookie_raw, message_template, delay)

    return render_template("index.html", result=result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
