"""
1132 Web 程式設計 - 第 2 次作業
簡易會員系統（Flask + JSON 檔案儲存）
"""

import json
import os
from functools import wraps

from flask import Flask, render_template, request, redirect, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-me")

USERS_FILE = "users.json"


# ── JSON 操作函式 ──────────────────────────────────────────────


def init_json_file(file_path: str) -> None:
    """若 JSON 檔案不存在或格式錯誤，建立含預設管理員的初始檔案。"""
    default_data = {
        "users": [
            {
                "username": "admin",
                "email": "admin@example.com",
                "password": "admin123",
                "phone": "0912345678",
                "birthdate": "1990-01-01",
            }
        ]
    }
    if not os.path.exists(file_path):
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(default_data, f, ensure_ascii=False, indent=2)
        return
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "users" not in data:
            raise ValueError
    except (json.JSONDecodeError, ValueError):
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(default_data, f, ensure_ascii=False, indent=2)


def read_users(file_path: str) -> dict:
    """從 JSON 檔案讀取所有使用者資料，回傳 dict。"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return {"users": []}


def save_users(file_path: str, data: dict) -> bool:
    """將使用者資料寫入 JSON 檔案，成功回傳 True，失敗回傳 False。"""
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False


# ── 驗證函式 ──────────────────────────────────────────────────


def validate_register(form_data: dict, users: list) -> dict:
    """
    驗證註冊表單資料。
    回傳 {"success": True, "data": {...}} 或 {"success": False, "error": "訊息"}
    """
    username = form_data.get("username", "").strip()
    email = form_data.get("email", "").strip()
    password = form_data.get("password", "").strip()
    phone = form_data.get("phone", "").strip()
    birthdate = form_data.get("birthdate", "").strip()

    if not username:
        return {"success": False, "error": "帳號為必填欄位"}
    if not email:
        return {"success": False, "error": "Email 為必填欄位"}
    if not password:
        return {"success": False, "error": "密碼為必填欄位"}
    if not birthdate:
        return {"success": False, "error": "出生日期為必填欄位"}

    if "@" not in email or "." not in email:
        return {"success": False, "error": "Email 格式不正確"}

    if len(password) < 6 or len(password) > 16:
        return {"success": False, "error": "密碼須為 6-16 個字元"}

    if phone:
        if len(phone) != 10 or not phone.startswith("09") or not phone.isdigit():
            return {"success": False, "error": "電話格式不正確（須為 09 開頭的 10 位數字）"}

    for user in users:
        if user["username"] == username:
            return {"success": False, "error": "帳號已被使用"}
        if user["email"] == email:
            return {"success": False, "error": "Email 已被使用"}

    return {
        "success": True,
        "data": {
            "username": username,
            "email": email,
            "password": password,
            "phone": phone,
            "birthdate": birthdate,
        },
    }


def verify_login(email: str, password: str, users: list) -> dict:
    """
    驗證登入憑證。
    回傳 {"success": True, "data": {...}} 或 {"success": False, "error": "訊息"}
    """
    for user in users:
        if user["email"] == email and user["password"] == password:
            return {"success": True, "data": user}
    return {"success": False, "error": "Email 或密碼錯誤"}


# ── Jinja2 自訂 Filter ────────────────────────────────────────


@app.template_filter("mask_phone")
def mask_phone(phone: str) -> str:
    """將電話中段遮罩：0912345678 → 0912****78"""
    if not phone:
        return "-"
    return phone[:4] + "****" + phone[-2:]


@app.template_filter("format_tw_date")
def format_tw_date(date_str: str) -> str:
    """將西元日期轉換為民國年：1990-01-01 → 民國79年01月01日"""
    if not date_str:
        return "-"
    try:
        year, month, day = date_str.split("-")
        roc_year = int(year) - 1911
        return f"民國{roc_year}年{int(month):02d}月{int(day):02d}日"
    except (ValueError, AttributeError):
        return date_str


# ── Auth helpers ───────────────────────────────────────────────


def login_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("username"):
            return redirect(url_for("error_route", message="請先登入"))
        return view_func(*args, **kwargs)

    return wrapper


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("username"):
            return redirect(url_for("error_route", message="請先登入"))
        if not session.get("is_admin"):
            return redirect(url_for("error_route", message="無權限訪問"))
        return view_func(*args, **kwargs)

    return wrapper


def validate_phone(phone: str) -> bool:
    if not phone:
        return True
    return len(phone) == 10 and phone.startswith("09") and phone.isdigit()


def validate_password(password: str) -> bool:
    return 6 <= len(password) <= 16


def email_is_unique(email: str, users: list, *, exclude_username: str | None = None) -> bool:
    for u in users:
        if exclude_username and u.get("username") == exclude_username:
            continue
        if u.get("email") == email:
            return False
    return True


def get_user_by_username(users: list, username: str) -> dict | None:
    return next((u for u in users if u.get("username") == username), None)


# ── 初始化（module level，相容 flask run） ──────────────────────

init_json_file(USERS_FILE)


# ── 路由 ──────────────────────────────────────────────────────


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register_route():
    if request.method == "POST":
        data = read_users(USERS_FILE)
        users = data.get("users", [])
        result = validate_register(request.form.to_dict(), users)
        if result["success"]:
            users.append(result["data"])
            data["users"] = users
            save_users(USERS_FILE, data)
            return redirect(url_for("login_route"))
        return redirect(url_for("error_route", message=result["error"]))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login_route():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        data = read_users(USERS_FILE)
        users = data.get("users", [])
        result = verify_login(email, password, users)
        if result["success"]:
            session["username"] = result["data"]["username"]
            session["is_admin"] = result["data"]["username"] == "admin"
            return redirect(url_for("announcement"))
        return redirect(url_for("error_route", message=result["error"]))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/announcement")
@login_required
def announcement():
    return render_template("announcement.html")


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    data = read_users(USERS_FILE)
    users = data.get("users", [])
    username = session.get("username")
    user = get_user_by_username(users, username)
    if user is None:
        session.clear()
        return redirect(url_for("error_route", message="使用者不存在，請重新登入"))

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        birthdate = request.form.get("birthdate", "").strip()
        new_password = request.form.get("password", "").strip()

        if not email:
            return redirect(url_for("error_route", message="Email 為必填欄位"))
        if "@" not in email or "." not in email:
            return redirect(url_for("error_route", message="Email 格式不正確"))
        if not birthdate:
            return redirect(url_for("error_route", message="出生日期為必填欄位"))
        if not validate_phone(phone):
            return redirect(url_for("error_route", message="電話格式不正確（須為 09 開頭的 10 位數字）"))
        if not email_is_unique(email, users, exclude_username=username):
            return redirect(url_for("error_route", message="Email 已被使用"))
        if new_password and not validate_password(new_password):
            return redirect(url_for("error_route", message="密碼須為 6-16 個字元"))

        user["email"] = email
        user["phone"] = phone
        user["birthdate"] = birthdate
        if new_password:
            user["password"] = new_password

        save_users(USERS_FILE, {"users": users})
        return redirect(url_for("profile"))

    return render_template("profile.html", user=user)


@app.route("/users")
@admin_required
def users_list_route():
    data = read_users(USERS_FILE)
    user_list = data.get("users", [])
    return render_template("users.html", users=user_list)


@app.route("/users/<username>/edit", methods=["GET", "POST"])
@admin_required
def edit_user_route(username):
    data = read_users(USERS_FILE)
    users = data.get("users", [])
    user = get_user_by_username(users, username)
    if user is None:
        return redirect(url_for("error_route", message="使用者不存在"))

    if request.method == "POST":
        phone = request.form.get("phone", "").strip()
        birthdate = request.form.get("birthdate", "").strip()
        new_password = request.form.get("password", "").strip()

        if not birthdate:
            return redirect(url_for("error_route", message="出生日期為必填欄位"))
        if not validate_phone(phone):
            return redirect(url_for("error_route", message="電話格式不正確（須為 09 開頭的 10 位數字）"))
        if new_password and not validate_password(new_password):
            return redirect(url_for("error_route", message="密碼須為 6-16 個字元"))

        user["phone"] = phone
        user["birthdate"] = birthdate
        if new_password:
            user["password"] = new_password

        save_users(USERS_FILE, {"users": users})
        return redirect(url_for("users_list_route"))

    return render_template("edit_user.html", user=user)


@app.route("/users/<username>/delete", methods=["POST"])
@admin_required
def delete_user_route(username):
    current = session.get("username")
    if username == "admin":
        return redirect(url_for("error_route", message="不可刪除 admin 帳號"))
    if username == current:
        return redirect(url_for("error_route", message="不可刪除自己"))

    data = read_users(USERS_FILE)
    users = data.get("users", [])
    if get_user_by_username(users, username) is None:
        return redirect(url_for("error_route", message="使用者不存在"))

    users = [u for u in users if u.get("username") != username]
    save_users(USERS_FILE, {"users": users})
    return redirect(url_for("users_list_route"))


@app.route("/error")
def error_route():
    message = request.args.get("message", "發生未知錯誤")
    return render_template("error.html", message=message)


if __name__ == "__main__":
    app.run(debug=True)
