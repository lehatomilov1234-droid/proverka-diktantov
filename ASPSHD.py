import tkinter as tk
from tkinter import ttk
from tkinter import messagebox
from tkinter import filedialog
import sqlite3
import os
import requests
import json
import pymorphy3
from PIL import Image, ImageTk
import difflib
import re
import threading
import base64
from google import genai
from google.genai import types

# --- ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ И НАСТРОЙКИ ---
DB_NAME = "aspshd_database.db"
CONFIG_FILE = "settings.json"

GEMINI_API_KEY = "AIzaSyBvjiwdETEjp6UNFVIKCJitq-LgMnjihOg"

current_theme = "light"
morph = None
is_online = True

gemini_client = genai.Client(api_key=GEMINI_API_KEY)

THEMES = {
    "light": {
        "bg": "#ECF0F1", "text": "#2C3E50", "btn_main": "#3498DB", "btn_text": "white",
        "entry_bg": "white", "entry_fg": "black", "accent": "#D5DBDB", "cursor": "black"
    },
    "dark": {
        "bg": "#1E1E1E", "text": "#DCDCDC", "btn_main": "#3E3E3E", "btn_text": "#DCDCDC",
        "entry_bg": "#2D2D2D", "entry_fg": "#FFFFFF", "accent": "#333333", "cursor": "white"
    }
}


# --- ФУНКЦИИ ИНИЦИАЛИЗАЦИИ ---
def load_settings():
    global current_theme
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                data = json.load(f)
                current_theme = data.get("theme", "light")
        except:
            current_theme = "light"


def save_settings():
    with open(CONFIG_FILE, "w") as f:
        json.dump({"theme": current_theme}, f)


def init_pymorphy():
    global morph
    morph = pymorphy3.MorphAnalyzer()


def check_network():
    global is_online
    try:
        requests.get("https://api.languagetoolplus.com/v2/languages", timeout=2)
        is_online = True
    except:
        is_online = False


def check_and_create_db():
    db_exists = os.path.exists(DB_NAME)
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    if not db_exists:
        cursor.execute(
            '''CREATE TABLE IF NOT EXISTS texts (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, work_type TEXT, content TEXT)''')
        conn.commit()
    conn.close()

def extract_text_from_image(image_path):
    try:
        if not os.path.exists(image_path):
            return ""

        with open(image_path, "rb") as f:
            image_bytes = f.read()

        mime_type = "image/jpeg"

        if image_path.lower().endswith(".png"):
            mime_type = "image/png"

        response = gemini_client.models.generate_content(
            model="gemini-3.1-flash-lite-preview",
            contents=[
                """
Извлеки весь текст с изображения максимально точно.

Правила:
- Не добавляй комментарии
- Не исправляй ошибки
- Не добавляй пояснения
- Не извлекай текст карандашом
- Выдели абзац отступом
- Верни только текст
""",
                types.Part.from_bytes(
                    data=image_bytes,
                    mime_type=mime_type
                )
            ]
        )

        if not response.text:
            return ""

        return response.text.strip()

    except Exception as e:
        print("OCR ERROR:", e)
        return ""

# --- GEMINI OCR ---

def extract_text_from_multiple_images(image_paths):
    full_text = []

    for path in image_paths:
        text = extract_text_from_image(path)
        if text:
            full_text.append(text)

    return "\n".join(full_text)


def split_ocr_text(full_text, original_text):
    text = full_text.replace("\r", "")

    dictation_part = ""
    task1_part = ""
    task2_part = ""

    start_index = 0

    original_start = original_text.strip()[:30].lower()

    lowered = text.lower()

    idx = lowered.find(original_start)

    if idx != -1:
        start_index = idx

    text = text[start_index:]

    match1 = re.search(r'\b1\b', text)
    match2 = re.search(r'\b2\b', text)
    match3 = re.search(r'\b3\b', text)

    if match1:
        dictation_part = text[:match1.start()].strip()

        if match2:
            task1_part = text[match1.start():match2.start()].strip()

            if match3:
                raw_task2 = text[match2.end():match3.start()]
            else:
                raw_task2 = text[match2.end():]
            raw_task2 = re.sub(
                r'^[\s\.\)\(\-—:;,_]+',
                '',
                raw_task2
            )

            task2_part = raw_task2.strip()

        else:
            task1_part = text[match1.start():].strip()

    else:
        dictation_part = text.strip()

    return dictation_part, task1_part, task2_part


def fill_gender_matrix(task1_text, col1_widget, col2_widget, col3_widget):
    lines = []

    for line in task1_text.splitlines():
        cleaned = line.strip()

        if cleaned:
            lines.append(cleaned)

    if not lines:
        return

    # Удаляем строку с заголовками
    lines = lines[1:]

    col1 = []
    col2 = []
    col3 = []

    for line in lines:
        words = line.split()

        if len(words) >= 1:
            col1.append(words[0])

        if len(words) >= 2:
            col2.append(words[1])

        if len(words) >= 3:
            col3.append(words[2])

    col1_widget.delete("1.0", tk.END)
    col2_widget.delete("1.0", tk.END)
    col3_widget.delete("1.0", tk.END)

    col1_widget.insert(tk.END, "\n".join(col1))
    col2_widget.insert(tk.END, "\n".join(col2))
    col3_widget.insert(tk.END, "\n".join(col3))

# --- ГЛАВНОЕ ОКНО ---
def open_main_app(previous_window=None):
    global current_theme
    if previous_window: previous_window.destroy()
    colors = THEMES[current_theme]

    main_root = tk.Tk()
    main_root.title("АСПШД - Главное меню")
    main_root.geometry("600x620")
    main_root.configure(bg=colors["bg"])

    def toggle_theme():
        global current_theme
        current_theme = "dark" if current_theme == "light" else "light"
        save_settings()
        open_main_app(main_root)

    btn_theme = tk.Button(main_root, text="☀️" if current_theme == "light" else "🌙", font=("Arial", 12),
                          bg=colors["bg"], fg=colors["text"], bd=0, cursor="hand2", command=toggle_theme)
    btn_theme.pack(anchor="ne", padx=10, pady=10)

    tk.Label(main_root, text="Главное меню АСПШД", font=("Arial", 22, "bold"), bg=colors["bg"], fg=colors["text"]).pack(
        pady=(10, 20))

    btn_style = {"font": ("Arial", 14, "bold"), "fg": colors["btn_text"], "activebackground": "#2980B9",
                 "cursor": "hand2", "bd": 2, "relief": "flat"}
    pack_params = {"pady": 10, "padx": 80, "fill": "x", "ipadx": 20, "ipady": 10}

    tk.Button(main_root, text="Загрузить / создать диктанты", **btn_style, bg=colors["btn_main"],
              command=lambda: open_dictation_manager(main_root)).pack(**pack_params)
    tk.Button(main_root, text="Начать проверку диктантов", **btn_style,
              bg="#27AE60" if current_theme == "light" else "#2D6A4F",
              command=lambda: open_dictation_checker(main_root)).pack(**pack_params)
    tk.Button(main_root, text="Редактирование диктантов", **btn_style,
              bg="#F39C12" if current_theme == "light" else "#B9770E",
              command=lambda: open_edit_manager(main_root)).pack(**pack_params)
    tk.Button(main_root, text="Удаление диктантов", **btn_style,
              bg="#E74C3C" if current_theme == "light" else "#7B241C",
              command=lambda: open_delete_manager(main_root)).pack(**pack_params)

    main_root.mainloop()


# --- ОБЩАЯ ФУНКЦИЯ ДЛЯ ГОРЯЧИХ КЛАВИШ ---
def setup_universal_hotkeys(widget):
    def handle_hotkeys(event):
        if event.state & 0x0004:
            char = event.keysym.lower()
            if event.keycode == 86 or char in ('v', 'м'):
                widget.event_generate("<<Paste>>"); return "break"
            elif event.keycode == 67 or char in ('c', 'с'):
                widget.event_generate("<<Copy>>"); return "break"
            elif event.keycode == 88 or char in ('x', 'ч'):
                widget.event_generate("<<Cut>>"); return "break"
            elif event.keycode == 65 or char in ('a', 'ф'):
                if isinstance(widget, tk.Entry):
                    widget.select_range(0, tk.END)
                elif isinstance(widget, tk.Text):
                    widget.tag_add(tk.SEL, "1.0", tk.END)
                return "break"

    widget.bind("<Key>", handle_hotkeys)


# --- ОКНО 1: СОЗДАНИЕ ДИКТАНТОВ ---
def open_dictation_manager(previous_window):
    previous_window.destroy()
    colors = THEMES[current_theme]

    manager_window = tk.Tk()
    manager_window.title("АСПШД - Создание диктанта")
    manager_window.geometry("1100x800")
    manager_window.configure(bg=colors["bg"])

    tk.Label(manager_window, text="Создание нового диктанта", font=("Arial", 18, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(pady=10)

    top_frame = tk.Frame(manager_window, bg=colors["bg"])
    top_frame.pack(fill="x", padx=20, pady=5)
    name_frame = tk.Frame(top_frame, bg=colors["bg"])
    name_frame.pack(side="left", fill="x", expand=True)
    tk.Label(name_frame, text="Название диктанта:", font=("Arial", 10), bg=colors["bg"], fg=colors["text"]).pack(
        anchor="w")
    title_entry = tk.Entry(name_frame, font=("Arial", 12), bg=colors["entry_bg"], fg=colors["entry_fg"],
                           insertbackground=colors["cursor"])
    title_entry.pack(fill="x", padx=(0, 10))

    type_frame = tk.Frame(top_frame, bg=colors["bg"])
    type_frame.pack(side="right")
    tk.Label(type_frame, text="Вид работы:", font=("Arial", 10), bg=colors["bg"], fg=colors["text"]).pack(anchor="w")
    work_types = ("Контрольное списывание", "Контрольный диктант", "Словарный диктант", "Проверочный диктант",
                  "Административный промежуточный контрольный диктант", "Административный итоговый контрольный диктант")
    work_type_combo = ttk.Combobox(type_frame, font=("Arial", 11), width=45, values=work_types, state="readonly")
    work_type_combo.set(work_types[1])
    work_type_combo.pack()

    buttons_frame = tk.Frame(manager_window, bg=colors["bg"])
    buttons_frame.pack(side="bottom", fill="x", padx=20, pady=20)

    middle_frame = tk.Frame(manager_window, bg=colors["bg"])
    middle_frame.pack(side="top", fill="both", expand=True, padx=20, pady=5)

    photo_frame = tk.Frame(middle_frame, bg=colors["bg"])
    photo_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
    tk.Label(photo_frame, text="Оригинал (шпаргалка, до 3 фото):", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(side="top", anchor="w")

    photo_state = {
        "images": [],
        "pil_images": [],
        "current_index": 0
    }
    def update_gallery_ui():
        if not photo_state["images"]:
            image_label.config(
                image="",
                text="Нет изображения"
            )
            image_label.image = None
            return
        idx = photo_state["current_index"]
        total = len(photo_state["images"])
        current_image = photo_state["images"][idx]

        image_label.config(
            image=current_image,
            text=""
        )

        image_label.image = current_image

        lbl_photo_info.config(text=f"Фото {idx + 1} из {total}")
        btn_prev_photo.config(state="normal" if idx > 0 else "disabled")
        btn_next_photo.config(state="normal" if idx < total - 1 else "disabled")
        
    def show_prev_photo():
        if photo_state["current_index"] > 0: photo_state["current_index"] -= 1; update_gallery_ui()

    def show_next_photo():
        if photo_state["current_index"] < len(photo_state["images"]) - 1: photo_state[
            "current_index"] += 1; update_gallery_ui()

    def rotate_current_photo(angle):
        if not photo_state["pil_images"]:
            return
        idx = photo_state["current_index"]

        current_pil = photo_state["pil_images"][idx]

        rotated = current_pil.rotate(
            angle,
            expand=True
        )

        photo_state["pil_images"][idx] = rotated

        preview = rotated.copy()
        preview.thumbnail((450, 450))

        tk_image = ImageTk.PhotoImage(preview)

        photo_state["images"][idx] = tk_image

        image_label.config(image=tk_image)
        image_label.image = tk_image
    def load_photos():
        filepaths = filedialog.askopenfilenames(title="Выберите фото учебника",
                                                filetypes=[("Изображения", "*.jpg *.jpeg *.png")])
        if not filepaths: return
        if len(filepaths) > 3: filepaths = filepaths[:3]
        photo_state["images"].clear();
        photo_state["pil_images"].clear()
        photo_state["current_index"] = 0
        for path in filepaths:
            try:
                img = Image.open(path);
                img.thumbnail((450, 450))
                photo_state["images"].append(ImageTk.PhotoImage(img))
            except:
                pass
        if photo_state["images"]: update_gallery_ui()

    tk.Button(photo_frame, text="📁 Загрузить фото...", font=("Arial", 10), bg=colors["accent"], fg=colors["text"],
              command=load_photos).pack(side="bottom", pady=5)
    gallery_nav_frame = tk.Frame(photo_frame, bg=colors["bg"])
    gallery_nav_frame.pack(side="bottom", fill="x", pady=5)
    btn_prev_photo = tk.Button(gallery_nav_frame, text="⬅", font=("Arial", 12, "bold"), bg=colors["accent"],
                               fg=colors["text"], state="disabled", command=show_prev_photo)
    btn_prev_photo.pack(side="left", padx=5)
    lbl_photo_info = tk.Label(gallery_nav_frame, text="0 из 0", font=("Arial", 10), bg=colors["bg"], fg=colors["text"])
    lbl_photo_info.pack(side="left", expand=True)
    btn_next_photo = tk.Button(gallery_nav_frame, text="➡️", font=("Arial", 12, "bold"), bg=colors["accent"],
                               fg=colors["text"], state="disabled", command=show_next_photo)
    btn_next_photo.pack(side="right", padx=5)

    image_label = tk.Label(photo_frame, bg=colors["entry_bg"], text="Нет фото", font=("Arial", 14), fg=colors["text"])
    image_label.pack(side="top", fill="both", expand=True, pady=5)

    text_frame = tk.Frame(middle_frame, bg=colors["bg"])
    text_frame.pack(side="right", fill="both", expand=True, padx=(10, 0))
    tk.Label(text_frame, text="Текст диктанта:", font=("Arial", 12, "bold"), bg=colors["bg"], fg=colors["text"]).pack(
        anchor="w")
    content_text = tk.Text(text_frame, font=("Arial", 12), wrap="word", height=14, bg=colors["entry_bg"],
                           fg=colors["entry_fg"], insertbackground=colors["cursor"])
    content_text.pack(fill="both", expand=True, pady=(0, 10))
    content_text.tag_configure("error_highlight", background="#F1C40F", foreground="black")

    tk.Label(text_frame, text="Результат проверки:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w")
    error_display = tk.Text(text_frame, font=("Arial", 10), wrap="word", height=6, bg=colors["entry_bg"],
                            fg=colors["entry_fg"])
    error_display.pack(fill="x", pady=(0, 5))
    error_display.insert(tk.END, "Здесь появятся результаты проверки на опечатки...")
    error_display.config(state="disabled")

    setup_universal_hotkeys(title_entry);
    setup_universal_hotkeys(content_text)

    def check_spelling():
        text_to_check = content_text.get("1.0", "end-1c").strip()
        if not text_to_check: return
        content_text.tag_remove("error_highlight", "1.0", tk.END)
        error_display.config(state="normal")
        error_display.delete("1.0", tk.END)
        error_display.insert(tk.END, "Проверка...")
        error_display.config(state="disabled")
        manager_window.update()
        try:
            response = requests.post("https://api.languagetoolplus.com/v2/check",
                                     data={"text": text_to_check, "language": "ru"})
            matches = response.json().get("matches", [])
            error_display.config(state="normal")
            error_display.delete("1.0", tk.END)
            if not matches:
                error_display.insert(tk.END, "✅ Ошибок не найдено!")
            else:
                for i, match in enumerate(matches):
                    offset, length = match['offset'], match['length']
                    content_text.tag_add("error_highlight", f"1.0 + {offset} chars", f"1.0 + {offset + length} chars")
                    bad_word = text_to_check[offset: offset + length]
                    error_display.insert(tk.END, f"{i + 1}. «{bad_word}»: {match['message']}\n")
            error_display.config(state="disabled")
        except:
            pass

    def save_and_close():
        title = title_entry.get().strip();
        work_type = work_type_combo.get().strip();
        content = content_text.get("1.0", "end-1c").strip()
        if not title or not content or not work_type:
            messagebox.showerror("Ошибка", "Все поля должны быть заполнены!")
            return
        conn = sqlite3.connect(DB_NAME);
        cursor = conn.cursor()
        cursor.execute("INSERT INTO texts (title, work_type, content) VALUES (?, ?, ?)", (title, work_type, content))
        conn.commit();
        conn.close()
        messagebox.showinfo("Успех", f"Запись '{title}' сохранена!")
        title_entry.delete(0, tk.END);
        content_text.delete("1.0", tk.END)

    tk.Button(buttons_frame, text="⬅ Назад", font=("Arial", 12, "bold"), bg=colors["accent"], fg=colors["text"],
              cursor="hand2", command=lambda: open_main_app(manager_window)).pack(side="left", ipady=5, ipadx=15)
    tk.Button(buttons_frame, text="💾 Сохранить диктант", font=("Arial", 12, "bold"), bg="#27AE60", fg="white",
              cursor="hand2", command=save_and_close).pack(side="right", ipady=5, ipadx=15)
    tk.Button(buttons_frame, text="🔍 Проверить ошибки", font=("Arial", 12, "bold"), bg="#F39C12", fg="white",
              cursor="hand2", command=check_spelling).pack(side="right", padx=15, ipady=5, ipadx=15)

    manager_window.mainloop()


# --- ОКНО 2: РЕДАКТИРОВАНИЕ ДИКТАНТОВ ---
def open_edit_manager(previous_window):
    previous_window.destroy()
    colors = THEMES[current_theme]

    edit_window = tk.Tk()
    edit_window.title("АСПШД - Редактирование диктантов")
    edit_window.geometry("1000x750")
    edit_window.configure(bg=colors["bg"])

    tk.Label(edit_window, text="Редактирование базы диктантов", font=("Arial", 18, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(side="top", pady=10)

    search_frame = tk.Frame(edit_window, bg=colors["bg"])
    search_frame.pack(side="top", fill="x", padx=20, pady=5)
    tk.Label(search_frame, text="🔍 Поиск диктанта:", font=("Arial", 12), bg=colors["bg"], fg=colors["text"]).pack(
        side="left")
    search_entry = tk.Entry(search_frame, font=("Arial", 12), bg=colors["entry_bg"], fg=colors["entry_fg"],
                            insertbackground=colors["cursor"])
    search_entry.pack(side="left", fill="x", expand=True, padx=10)

    title_frame = tk.Frame(edit_window, bg=colors["bg"])
    title_frame.pack(side="top", fill="x", padx=20, pady=5)
    tk.Label(title_frame, text="✏️ Название диктанта:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(side="left")
    edit_title_entry = tk.Entry(title_frame, font=("Arial", 14), bg=colors["entry_bg"], fg=colors["entry_fg"],
                                insertbackground=colors["cursor"])
    edit_title_entry.pack(side="left", fill="x", expand=True, padx=10)

    buttons_frame = tk.Frame(edit_window, bg=colors["bg"])
    buttons_frame.pack(side="bottom", fill="x", padx=20, pady=20)

    main_content_frame = tk.Frame(edit_window, bg=colors["bg"])
    main_content_frame.pack(side="top", fill="both", expand=True, padx=20, pady=10)

    left_frame = tk.Frame(main_content_frame, bg=colors["bg"])
    left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
    tk.Label(left_frame, text="Список базы данных:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w", pady=(0, 5))
    tree_scroll = tk.Scrollbar(left_frame)
    tree_scroll.pack(side="right", fill="y")

    style = ttk.Style()
    style.configure("Treeview", background=colors["entry_bg"], foreground=colors["entry_fg"],
                    fieldbackground=colors["entry_bg"])

    columns = ("id", "title", "work_type")
    tree = ttk.Treeview(left_frame, columns=columns, show="headings", yscrollcommand=tree_scroll.set)
    tree.heading("id", text="ID");
    tree.heading("title", text="Название");
    tree.heading("work_type", text="Вид")
    tree.column("id", width=30, anchor="center", stretch=False)
    tree.column("title", width=200, anchor="w")
    tree.column("work_type", width=120, anchor="w")
    tree.pack(fill="both", expand=True)
    tree_scroll.config(command=tree.yview)

    right_frame = tk.Frame(main_content_frame, bg=colors["bg"])
    right_frame.pack(side="right", fill="both", expand=True, padx=(10, 0))

    tk.Label(right_frame, text="Текст диктанта:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w", pady=(0, 5))
    edit_content_text = tk.Text(right_frame, font=("Arial", 12), wrap="word", bg=colors["entry_bg"],
                                fg=colors["entry_fg"], insertbackground=colors["cursor"], height=10)
    edit_content_text.pack(fill="both", expand=True, pady=(0, 10))
    edit_content_text.tag_configure("lt_highlight", background="#F1C40F", foreground="black")

    tk.Label(right_frame, text="Результат проверки:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w")
    error_display = tk.Text(right_frame, font=("Arial", 10), wrap="word", height=6, bg=colors["accent"],
                            fg=colors["text"])
    error_scroll = tk.Scrollbar(right_frame, command=error_display.yview)
    error_scroll.pack(side="right", fill="y", pady=(0, 5))
    error_display.pack(fill="x", pady=(0, 5))
    error_display.config(yscrollcommand=error_scroll.set)
    error_display.insert(tk.END, "Нажмите «Проверить ошибки» для запуска LanguageTool...")
    error_display.config(state="disabled")

    selected_dictation_id = None

    setup_universal_hotkeys(search_entry);
    setup_universal_hotkeys(edit_title_entry);
    setup_universal_hotkeys(edit_content_text)

    def load_data(search_term=""):
        for item in tree.get_children(): tree.delete(item)
        conn = sqlite3.connect(DB_NAME);
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, work_type FROM texts")
        rows = cursor.fetchall()
        conn.close()
        search_term = search_term.lower()
        for row in rows:
            if search_term in row[1].lower() or search_term in row[2].lower(): tree.insert("", tk.END, values=row)

    load_data()
    search_entry.bind("<KeyRelease>", lambda e: load_data(search_entry.get().strip()))

    def on_tree_select(event):
        nonlocal selected_dictation_id
        selected_item = tree.selection()
        if not selected_item: return
        selected_dictation_id = tree.item(selected_item[0], "values")[0]
        conn = sqlite3.connect(DB_NAME);
        cursor = conn.cursor()
        cursor.execute("SELECT title, content FROM texts WHERE id = ?", (selected_dictation_id,))
        result = cursor.fetchone()
        conn.close()

        if result:
            edit_content_text.tag_remove("lt_highlight", "1.0", tk.END)
            error_display.config(state="normal")
            error_display.delete("1.0", tk.END)
            error_display.insert(tk.END, "Нажмите «Проверить ошибки» для запуска LanguageTool...")
            error_display.config(state="disabled")
            edit_title_entry.delete(0, tk.END);
            edit_title_entry.insert(0, result[0])
            edit_content_text.delete("1.0", tk.END);
            edit_content_text.insert(tk.END, result[1])

    tree.bind("<<TreeviewSelect>>", on_tree_select)

    def check_spelling():
        text_to_check = edit_content_text.get("1.0", "end-1c").strip()
        if not text_to_check: return
        edit_content_text.tag_remove("lt_highlight", "1.0", tk.END)
        error_display.config(state="normal");
        error_display.delete("1.0", tk.END)
        error_display.insert(tk.END, "Выполняется запрос к LanguageTool, подождите...\n");
        error_display.config(state="disabled")
        edit_window.update()

        try:
            response = requests.post("https://api.languagetoolplus.com/v2/check",
                                     data={"text": text_to_check, "language": "ru"})
            matches = response.json().get("matches", [])
            error_display.config(state="normal");
            error_display.delete("1.0", tk.END)

            if not matches:
                error_display.insert(tk.END, "✅ Ошибок пунктуации и грамматики не найдено.")
            else:
                report = f"❌ Найдено потенциальных ошибок: {len(matches)}\n\n"
                for i, match in enumerate(matches):
                    offset, length = match['offset'], match['length']
                    edit_content_text.tag_add("lt_highlight", f"1.0 + {offset} chars", f"1.0 + {offset + length} chars")
                    message = match.get('message', '')
                    suggested_words = ", ".join([s.get('value') for s in match.get('replacements', [])[:5]])
                    report += f"⚠️ {i + 1}) {message}\n"
                    if suggested_words: report += f"   Предложения: {suggested_words}\n"
                    report += "\n"
                error_display.insert(tk.END, report)
        except:
            error_display.config(state="normal");
            error_display.delete("1.0", tk.END)
            error_display.insert(tk.END, "⚠️ Ошибка сети. Не удалось подключиться к серверу LanguageTool.\n")
        error_display.config(state="disabled")

    def save_changes():
        if not selected_dictation_id:
            messagebox.showwarning("Внимание", "Сначала выберите диктант из списка слева!")
            return
        new_title = edit_title_entry.get().strip();
        new_content = edit_content_text.get("1.0", "end-1c").strip()
        if not new_title or not new_content:
            messagebox.showerror("Ошибка", "Название и текст диктанта не могут быть пустыми!")
            return
        conn = sqlite3.connect(DB_NAME);
        cursor = conn.cursor()
        cursor.execute("UPDATE texts SET title = ?, content = ? WHERE id = ?",
                       (new_title, new_content, selected_dictation_id))
        conn.commit();
        conn.close()
        messagebox.showinfo("Успех", "Изменения успешно сохранены!")
        load_data(search_entry.get().strip())

    tk.Button(buttons_frame, text="⬅ Назад", font=("Arial", 12, "bold"), bg=colors["accent"], fg=colors["text"],
              cursor="hand2", command=lambda: open_main_app(edit_window)).pack(side="left", ipady=5, ipadx=15)
    tk.Button(buttons_frame, text="💾 Сохранить изменения", font=("Arial", 12, "bold"), bg="#27AE60", fg="white",
              cursor="hand2", command=save_changes).pack(side="right", ipady=5, ipadx=15)
    tk.Button(buttons_frame, text="🔍 Проверить ошибки", font=("Arial", 12, "bold"), bg="#F39C12", fg="white",
              cursor="hand2", command=check_spelling).pack(side="right", padx=15, ipady=5, ipadx=15)

    edit_window.mainloop()


# --- ОКНО 3: УДАЛЕНИЕ ДИКТАНТОВ ---
def open_delete_manager(previous_window):
    previous_window.destroy()
    colors = THEMES[current_theme]

    delete_window = tk.Tk()
    delete_window.title("АСПШД - Удаление диктантов")
    delete_window.geometry("1000x600")
    delete_window.configure(bg=colors["bg"])

    tk.Label(delete_window, text="Управление базой диктантов", font=("Arial", 18, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(pady=10)

    search_frame = tk.Frame(delete_window, bg=colors["bg"])
    search_frame.pack(fill="x", padx=20, pady=5)
    tk.Label(search_frame, text="🔍 Поиск (по названию или виду):", font=("Arial", 12), bg=colors["bg"],
             fg=colors["text"]).pack(side="left")
    search_entry = tk.Entry(search_frame, font=("Arial", 12), bg=colors["entry_bg"], fg=colors["entry_fg"],
                            insertbackground=colors["cursor"])
    search_entry.pack(side="left", fill="x", expand=True, padx=10)

    buttons_frame = tk.Frame(delete_window, bg=colors["bg"])
    buttons_frame.pack(side="bottom", pady=20, fill="x", padx=20)

    main_content_frame = tk.Frame(delete_window, bg=colors["bg"])
    main_content_frame.pack(side="top", fill="both", expand=True, padx=20, pady=10)

    left_frame = tk.Frame(main_content_frame, bg=colors["bg"])
    left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
    tk.Label(left_frame, text="Список базы данных:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w", pady=(0, 5))

    tree_scroll = tk.Scrollbar(left_frame)
    tree_scroll.pack(side="right", fill="y")

    style = ttk.Style()
    style.configure("Treeview", background=colors["entry_bg"], foreground=colors["entry_fg"],
                    fieldbackground=colors["entry_bg"])

    columns = ("id", "title", "work_type")
    tree = ttk.Treeview(left_frame, columns=columns, show="headings", yscrollcommand=tree_scroll.set)
    tree.heading("id", text="ID");
    tree.heading("title", text="Название диктанта");
    tree.heading("work_type", text="Вид работы")
    tree.column("id", width=50, anchor="center", stretch=False)
    tree.column("title", width=250, anchor="w")
    tree.column("work_type", width=150, anchor="w")
    tree.pack(fill="both", expand=True)
    tree_scroll.config(command=tree.yview)

    right_frame = tk.Frame(main_content_frame, bg=colors["bg"])
    right_frame.pack(side="right", fill="both", expand=True, padx=(10, 0))
    tk.Label(right_frame, text="Предпросмотр диктанта:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w", pady=(0, 5))
    preview_text = tk.Text(right_frame, font=("Arial", 12), wrap="word", bg=colors["entry_bg"], fg=colors["entry_fg"])
    preview_text.pack(fill="both", expand=True)
    preview_text.insert(tk.END, "Выберите диктант из списка слева, чтобы увидеть его текст перед удалением...")
    preview_text.config(state="disabled")

    def load_data(search_term=""):
        for item in tree.get_children(): tree.delete(item)
        conn = sqlite3.connect(DB_NAME);
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, work_type FROM texts")
        rows = cursor.fetchall()
        conn.close()
        search_term = search_term.lower()
        for row in rows:
            if search_term in row[1].lower() or search_term in row[2].lower(): tree.insert("", tk.END, values=row)

    load_data()
    search_entry.bind("<KeyRelease>", lambda e: load_data(search_entry.get().strip()))

    def on_tree_select(event):
        selected_item = tree.selection()
        if not selected_item: return
        item_id = tree.item(selected_item[0], "values")[0]
        conn = sqlite3.connect(DB_NAME);
        cursor = conn.cursor()
        cursor.execute("SELECT content FROM texts WHERE id = ?", (item_id,))
        result = cursor.fetchone()
        conn.close()
        if result:
            preview_text.config(state="normal")
            preview_text.delete("1.0", tk.END)
            preview_text.insert(tk.END, result[0])
            preview_text.config(state="disabled")

    tree.bind("<<TreeviewSelect>>", on_tree_select)

    def delete_selected():
        selected_item = tree.selection()
        if not selected_item:
            messagebox.showwarning("Внимание", "Сначала выделите диктант в таблице!")
            return
        item_values = tree.item(selected_item[0], "values")
        if messagebox.askyesno("Подтверждение",
                               f"Удалить диктант\n«{item_values[1]}»?\n\nЭто действие нельзя отменить."):
            conn = sqlite3.connect(DB_NAME);
            cursor = conn.cursor()
            cursor.execute("DELETE FROM texts WHERE id = ?", (item_values[0],))
            conn.commit();
            conn.close()
            load_data(search_entry.get().strip())
            preview_text.config(state="normal")
            preview_text.delete("1.0", tk.END);
            preview_text.insert(tk.END, "Диктант успешно удален.")
            preview_text.config(state="disabled")
            messagebox.showinfo("Успешно", "Диктант удален.")

    tk.Button(buttons_frame, text="⬅ Назад", font=("Arial", 12, "bold"), bg=colors["accent"], fg=colors["text"],
              cursor="hand2", command=lambda: open_main_app(delete_window)).pack(side="left", ipady=5, ipadx=15)
    tk.Button(buttons_frame, text="🗑 Удалить выбранное", font=("Arial", 12, "bold"),
              bg="#E74C3C" if current_theme == "light" else "#7B241C", fg="white", cursor="hand2",
              command=delete_selected).pack(side="right", ipady=5, ipadx=15)

    delete_window.mainloop()


# --- ОКНО 4: ПРОВЕРКА ДИКТАНТОВ (ПОДГОТОВКА) ---
def open_dictation_checker(previous_window):
    previous_window.destroy()
    colors = THEMES[current_theme]

    checker_window = tk.Tk()
    checker_window.title("АСПШД - Подготовка к проверке")
    checker_window.geometry("1000x750")
    checker_window.configure(bg=colors["bg"])

    tk.Label(checker_window, text="Выбор диктанта для проверки", font=("Arial", 18, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(side="top", pady=10)

    search_frame = tk.Frame(checker_window, bg=colors["bg"])
    search_frame.pack(side="top", fill="x", padx=20, pady=5)
    tk.Label(search_frame, text="🔍 Поиск диктанта (название/тип):", font=("Arial", 12), bg=colors["bg"],
             fg=colors["text"]).pack(side="left")
    search_entry = tk.Entry(search_frame, font=("Arial", 12), bg=colors["entry_bg"], fg=colors["entry_fg"],
                            insertbackground=colors["cursor"])
    search_entry.pack(side="left", fill="x", expand=True, padx=10)

    buttons_frame = tk.Frame(checker_window, bg=colors["bg"])
    buttons_frame.pack(side="bottom", fill="x", padx=20, pady=20)

    tk.Button(buttons_frame, text="⬅ Назад", font=("Arial", 12), bg=colors["accent"], fg=colors["text"],
              command=lambda: open_main_app(checker_window)).pack(side="left", ipady=5, ipadx=10)

    def start_checking_process():
        if not tree.selection():
            messagebox.showwarning("Внимание", "Пожалуйста, сначала выберите оригинальный диктант из списка слева!")
            return
        selected_id = tree.item(tree.selection()[0], "values")[0]
        selected_title = tree.item(tree.selection()[0], "values")[1]
        selected_work_type = session_work_type.get()

        conn = sqlite3.connect(DB_NAME);
        cursor = conn.cursor()
        cursor.execute("SELECT content FROM texts WHERE id = ?", (selected_id,))
        original_text = cursor.fetchone()[0]
        conn.close()

        open_checking_process_window(checker_window, selected_title, original_text, selected_work_type)

    tk.Button(buttons_frame, text="🚀 Начать проверку работ", font=("Arial", 14, "bold"), bg=colors["btn_main"],
              fg=colors["btn_text"], cursor="hand2", command=start_checking_process).pack(side="right", ipady=5,
                                                                                          ipadx=10)

    settings_frame = tk.Frame(checker_window, bg=colors["accent"], bd=2, relief="groove")
    settings_frame.pack(side="bottom", fill="x", padx=20, pady=10)
    tk.Label(settings_frame, text="Параметры проверки", font=("Arial", 12, "bold"), bg=colors["accent"],
             fg=colors["text"]).pack(pady=(5, 5))
    combo_frame = tk.Frame(settings_frame, bg=colors["accent"])
    combo_frame.pack(pady=5)
    tk.Label(combo_frame, text="Вид проверяемой работы:", font=("Arial", 11), bg=colors["accent"],
             fg=colors["text"]).pack(side="left", padx=5)
    work_types = ("Контрольное списывание", "Контрольный диктант", "Словарный диктант", "Проверочный диктант",
                  "Административный промежуточный контрольный диктант", "Административный итоговый контрольный диктант")
    session_work_type = ttk.Combobox(combo_frame, font=("Arial", 11), width=45, values=work_types, state="readonly")
    session_work_type.set("Контрольный диктант")
    session_work_type.pack(side="left", padx=5)

    main_content_frame = tk.Frame(checker_window, bg=colors["bg"])
    main_content_frame.pack(side="top", fill="both", expand=True, padx=20, pady=10)

    left_frame = tk.Frame(main_content_frame, bg=colors["bg"])
    left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
    tk.Label(left_frame, text="Список базы данных:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w", pady=(0, 5))
    tree_scroll = tk.Scrollbar(left_frame)
    tree_scroll.pack(side="right", fill="y")

    style = ttk.Style()
    style.configure("Treeview", background=colors["entry_bg"], foreground=colors["entry_fg"],
                    fieldbackground=colors["entry_bg"])

    columns = ("id", "title", "work_type")
    tree = ttk.Treeview(left_frame, columns=columns, show="headings", yscrollcommand=tree_scroll.set)
    tree.heading("id", text="ID");
    tree.heading("title", text="Название");
    tree.heading("work_type", text="Вид")
    tree.column("id", width=30, anchor="center", stretch=False)
    tree.column("title", width=200, anchor="w")
    tree.column("work_type", width=120, anchor="w")
    tree.pack(fill="both", expand=True)
    tree_scroll.config(command=tree.yview)

    right_frame = tk.Frame(main_content_frame, bg=colors["bg"])
    right_frame.pack(side="right", fill="both", expand=True, padx=(10, 0))
    tk.Label(right_frame, text="Оригинальный текст диктанта:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w", pady=(0, 5))
    original_text_display = tk.Text(right_frame, font=("Arial", 12), wrap="word", bg=colors["entry_bg"],
                                    fg=colors["entry_fg"])
    original_text_display.pack(fill="both", expand=True)
    original_text_display.insert(tk.END, "Выберите диктант из списка слева...")
    original_text_display.config(state="disabled")

    def load_data(search_term=""):
        for item in tree.get_children(): tree.delete(item)
        conn = sqlite3.connect(DB_NAME);
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, work_type FROM texts")
        rows = cursor.fetchall()
        conn.close()
        search_term = search_term.lower()
        for row in rows:
            if search_term in row[1].lower() or search_term in row[2].lower(): tree.insert("", tk.END, values=row)

    load_data()

    search_entry.bind("<KeyRelease>", lambda e: load_data(search_entry.get().strip()))

    def on_tree_select(event):
        selected_item = tree.selection()
        if not selected_item: return
        item_id = tree.item(selected_item[0], "values")[0]
        conn = sqlite3.connect(DB_NAME);
        cursor = conn.cursor()
        cursor.execute("SELECT content FROM texts WHERE id = ?", (item_id,))
        result = cursor.fetchone()
        conn.close()
        if result:
            original_text_display.config(state="normal")
            original_text_display.delete("1.0", tk.END)
            original_text_display.insert(tk.END, result[0])
            original_text_display.config(state="disabled")

    tree.bind("<<TreeviewSelect>>", on_tree_select)

    checker_window.mainloop()


# --- ОКНО 5: ПРОЦЕСС ПРОВЕРКИ ---
def open_checking_process_window(previous_window, original_title, original_text, selected_work_type):
    previous_window.withdraw()
    colors = THEMES[current_theme]

    process_window = tk.Toplevel()
    process_window.title("АСПШД - Процесс проверки")
    process_window.geometry("1200x850")
    process_window.configure(bg=colors["bg"])

    grading_rules = {
        "Контрольное списывание": {"Q": 1, "W": 0.5, "L": 10},
        "Контрольный диктант": {"Q": 1, "W": 0.5, "L": 10},
        "Словарный диктант": {"Q": 1, "W": 0.5, "L": 10},
        "Проверочный диктант": {"Q": 1, "W": 0.5, "L": 10},
        "Административный промежуточный контрольный диктант": {"Q": 1, "W": 0.5, "L": 10},
        "Административный итоговый контрольный диктант": {"Q": 1, "W": 0.5, "L": 10}
    }
    current_rules = grading_rules.get(selected_work_type, {"Q": 1, "W": 0.5, "L": 10})
    Q, W, L = current_rules["Q"], current_rules["W"], current_rules["L"]

    tk.Label(process_window, text=f"Проверка работы: «{original_title}»", font=("Arial", 16, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(side="top", pady=(15, 5))

    buttons_frame = tk.Frame(process_window, bg=colors["bg"])
    buttons_frame.pack(side="bottom", fill="x", padx=20, pady=(0, 20))
    bottom_frame = tk.Frame(process_window, bg=colors["bg"])
    bottom_frame.pack(side="bottom", fill="x", padx=20, pady=10)
    middle_frame = tk.Frame(process_window, bg=colors["bg"])
    middle_frame.pack(side="top", fill="both", expand=True, padx=20, pady=5)

    # --- СЕРЕДИНА: ФОТО ---
    photo_frame = tk.Frame(middle_frame, bg=colors["bg"])
    photo_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))

    photo_state = {
        "images": [],
        "pil_images": [],
        "current_index": 0
    }
    def update_gallery_ui():
        if not photo_state["images"]:
            image_label.config(
                image="",
                text="Нет изображения"
            )
            image_label.image = None
            return

        idx = photo_state["current_index"]
        total = len(photo_state["images"])
        current_image = photo_state["images"][idx]
        image_label.config(
            image=current_image,
            text=""
        )
        image_label.image = current_image

        lbl_photo_info.config(text=f"Фото {idx + 1} из {total}")
        btn_prev_photo.config(state="normal" if idx > 0 else "disabled")
        btn_next_photo.config(state="normal" if idx < total - 1 else "disabled")        

    def show_prev_photo():
        if photo_state["current_index"] > 0: photo_state["current_index"] -= 1; update_gallery_ui()

    def show_next_photo():
        if photo_state["current_index"] < len(photo_state["images"]) - 1: photo_state[
            "current_index"] += 1; update_gallery_ui()
        
    def rotate_current_photo(angle):
        if not photo_state["pil_images"]:
            return
        idx = photo_state["current_index"]
        # Текущее PIL изображение
        current_pil = photo_state["pil_images"][idx]
        # Поворот
        rotated = current_pil.rotate(
            angle,
            expand=True
        )
        # Сохраняем
        photo_state["pil_images"][idx] = rotated
        # Preview
        preview = rotated.copy()
        preview.thumbnail((450, 450))
        # Новый PhotoImage
        tk_image = ImageTk.PhotoImage(preview)
        # Обновляем
        photo_state["images"][idx] = tk_image
        # Перерисовываем
        image_label.config(image=tk_image)
        image_label.image = tk_image

    def load_photos():
        filepaths = filedialog.askopenfilenames(
            title="Выберите фото",
            filetypes=[("Изображения", "*.jpg *.jpeg *.png")]
        )
        if not filepaths:
            return
        if len(filepaths) > 3:
            filepaths = filepaths[:3]
        photo_state["images"].clear()
        photo_state["pil_images"].clear()
        photo_state["current_index"] = 0
        photo_state["paths"] = list(filepaths)
        for path in filepaths:
            try:
                img = Image.open(path)
                
                photo_state["pil_images"].append(img.copy())
                
                preview = img.copy()
                preview.thumbnail((450, 450))
                photo_state["images"].append(
                    ImageTk.PhotoImage(preview)
                )
            except:
                pass
        if photo_state["images"]:
            update_gallery_ui()

        def ocr_worker():
            try:
                student_text_display.delete("1.0", tk.END)
                student_text_display.insert(tk.END, "Идет распознавание текста...")

                full_text = extract_text_from_multiple_images(photo_state["paths"])

                dictation_text, task1_text, task2_text = split_ocr_text(
                    full_text,
                    original_text
                )

                student_text_display.delete("1.0", tk.END)
                student_text_display.insert(tk.END, dictation_text)

                task2_text_display.delete("1.0", tk.END)
                task2_text_display.insert(tk.END, task2_text)

                fill_gender_matrix(
                    task1_text,
                    col1_text,
                    col2_text,
                    col3_text
                    )

            except Exception as e:
                messagebox.showerror("OCR ошибка", str(e))

        threading.Thread(target=ocr_worker, daemon=True).start()

    tk.Label(photo_frame, text="Фотографии работы (до 3 шт):", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(side="top", anchor="w")
    tk.Button(photo_frame, text="📁 Загрузить фото...", font=("Arial", 10), bg=colors["accent"], fg=colors["text"],
              command=load_photos).pack(side="bottom", pady=5)

    gallery_nav_frame = tk.Frame(photo_frame, bg=colors["bg"])
    gallery_nav_frame.pack(side="bottom", fill="x", pady=5)
    rotate_frame = tk.Frame(photo_frame,bg=colors["bg"])

    rotate_frame.pack(side="bottom",pady=5)
    tk.Button(
        rotate_frame,
        text="↩ Влево",
        font=("Arial", 10, "bold"),
        bg=colors["accent"],fg=colors["text"],
        command=lambda: rotate_current_photo(90)
    ).pack(side="left", padx=5)
    tk.Button(
        rotate_frame,
        text="↪ Вправо",
        font=("Arial", 10, "bold"),
        bg=colors["accent"],
        fg=colors["text"],
        command=lambda: rotate_current_photo(-90)
    ).pack(side="left", padx=5)
    btn_prev_photo = tk.Button(gallery_nav_frame, text="⬅", font=("Arial", 12, "bold"), bg=colors["accent"],
                               fg=colors["text"], state="disabled", command=show_prev_photo)
    btn_prev_photo.pack(side="left", padx=5)
    lbl_photo_info = tk.Label(gallery_nav_frame, text="0 из 0", font=("Arial", 10), bg=colors["bg"], fg=colors["text"])
    lbl_photo_info.pack(side="left", expand=True)
    btn_next_photo = tk.Button(gallery_nav_frame, text="➡️", font=("Arial", 12, "bold"), bg=colors["accent"],
                               fg=colors["text"], state="disabled", command=show_next_photo)
    btn_next_photo.pack(side="right", padx=5)

    image_label = tk.Label(photo_frame, bg=colors["entry_bg"], text="Нет фото", font=("Arial", 14), fg=colors["text"])
    image_label.pack(side="top", fill="both", expand=True, pady=5)

    # --- СЕРЕДИНА: ТЕКСТЫ ---
    text_container_frame = tk.Frame(middle_frame, bg=colors["bg"])
    text_container_frame.pack(side="right", fill="both", expand=True, padx=(10, 0))

    dictation_frame = tk.Frame(text_container_frame, bg=colors["bg"])
    dictation_frame.pack(side="top", fill="both", expand=True, pady=(0, 5))

    tk.Label(dictation_frame, text="Текст диктанта:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w")
    student_text_display = tk.Text(dictation_frame, font=("Arial", 12), wrap="word", bg=colors["entry_bg"],
                                   fg=colors["entry_fg"], insertbackground=colors["cursor"], height=12)
    student_text_display.pack(fill="both", expand=True)

    grammar_container = tk.Frame(text_container_frame, bg=colors["bg"])
    grammar_container.pack(side="bottom", fill="x", pady=(5, 0))

    task1_frame = tk.Frame(grammar_container, bg=colors["bg"])
    task1_frame.pack(side="left", fill="both", expand=False)
    tk.Label(task1_frame, text="Задание 1 (Рода):", font=("Arial", 11, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w")

    matrix_frame = tk.Frame(task1_frame, bg=colors["bg"])
    matrix_frame.pack(fill="both", expand=True)
    for c in range(3): matrix_frame.columnconfigure(c, weight=0)

    headers = ["м.р.", "ж.р.", "с.р."]
    header_entries = []
    for i, h_text in enumerate(headers):
        ent = tk.Entry(matrix_frame, font=("Arial", 10, "bold"), justify="center", bg=colors["accent"],
                       fg=colors["text"], width=12)
        ent.insert(0, h_text)
        ent.grid(row=0, column=i, padx=1, pady=2, sticky="ew")
        header_entries.append(ent)
    header1, header2, header3 = header_entries

    col1_text = tk.Text(matrix_frame, font=("Arial", 11), wrap="word", bg=colors["entry_bg"], fg=colors["entry_fg"],
                        insertbackground=colors["cursor"], height=4, width=12)
    col1_text.grid(row=1, column=0, padx=1, pady=2, sticky="nsew")
    col2_text = tk.Text(matrix_frame, font=("Arial", 11), wrap="word", bg=colors["entry_bg"], fg=colors["entry_fg"],
                        insertbackground=colors["cursor"], height=4, width=12)
    col2_text.grid(row=1, column=1, padx=1, pady=2, sticky="nsew")
    col3_text = tk.Text(matrix_frame, font=("Arial", 11), wrap="word", bg=colors["entry_bg"], fg=colors["entry_fg"],
                        insertbackground=colors["cursor"], height=4, width=12)
    col3_text.grid(row=1, column=2, padx=1, pady=2, sticky="nsew")

    task2_frame = tk.Frame(grammar_container, bg=colors["bg"])
    task2_frame.pack(side="left", fill="both", expand=True, padx=(10, 0))
    tk.Label(task2_frame, text="Задание 2 (Орфография):", font=("Arial", 11, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w")
    task2_text_display = tk.Text(task2_frame, font=("Arial", 12), wrap="word", bg=colors["entry_bg"],
                                 fg=colors["entry_fg"], insertbackground=colors["cursor"], height=4)
    task2_text_display.pack(fill="both", expand=True, pady=(2, 0))

    def setup_universal_hotkeys(widget):
        def handle_hotkeys(event):
            if event.state & 0x0004:
                char = event.keysym.lower()
                if event.keycode == 86 or char in ('v', 'м'):
                    widget.event_generate("<<Paste>>"); return "break"
                elif event.keycode == 67 or char in ('c', 'с'):
                    widget.event_generate("<<Copy>>"); return "break"
                elif event.keycode == 88 or char in ('x', 'ч'):
                    widget.event_generate("<<Cut>>"); return "break"
                elif event.keycode == 65 or char in ('a', 'ф'):
                    widget.tag_add(tk.SEL, "1.0", tk.END); return "break"

        widget.bind("<Key>", handle_hotkeys)

    for t in (student_text_display, col1_text, col2_text, col3_text, task2_text_display):
        t.tag_configure("grammar_error", background="#E74C3C", foreground="white")
        t.tag_configure("lt_highlight", background="#F1C40F", foreground="black")
        t.tag_configure("diff_highlight", background="#FFB6C1", foreground="black")
        setup_universal_hotkeys(t)

    # --- НИЗ (Ошибки и Оценка) ---
    errors_container = tk.Frame(bottom_frame, bg=colors["bg"])
    errors_container.pack(side="left", fill="both", expand=True, padx=(0, 10))

    tk.Label(errors_container, text="Результат проверки:", font=("Arial", 12, "bold"), bg=colors["bg"],
             fg=colors["text"]).pack(anchor="w")
    error_display = tk.Text(errors_container, font=("Arial", 11), wrap="word", height=8, bg=colors["entry_bg"],
                            fg=colors["entry_fg"])
    error_scroll = tk.Scrollbar(errors_container, command=error_display.yview)
    error_scroll.pack(side="right", fill="y", pady=5)
    error_display.pack(side="left", fill="both", expand=True, pady=5)
    error_display.config(yscrollcommand=error_scroll.set)
    error_display.insert(tk.END, "Нажмите «Проверить работу».")
    error_display.config(state="disabled")

    grade_frame = tk.Frame(bottom_frame, bg=colors["accent"], bd=2, relief="groove")
    grade_frame.pack(side="right", fill="y")
    tk.Label(grade_frame, text="Калькулятор оценки", font=("Arial", 12, "bold"), bg=colors["accent"],
             fg=colors["text"]).grid(row=0, column=0, columnspan=2, pady=(5, 10), padx=10)

    tk.Label(grade_frame, text="Грубые ошибки:", bg=colors["accent"], fg=colors["text"], font=("Arial", 10)).grid(row=1,
                                                                                                                  column=0,
                                                                                                                  sticky="e",
                                                                                                                  padx=5)
    entry_E = tk.Entry(grade_frame, width=5, font=("Arial", 12), justify="center", bg=colors["entry_bg"],
                       fg=colors["entry_fg"], insertbackground=colors["cursor"])
    entry_E.insert(0, "0");
    entry_E.grid(row=1, column=1, padx=10, pady=2)

    tk.Label(grade_frame, text="Легкие ошибки:", bg=colors["accent"], fg=colors["text"], font=("Arial", 10)).grid(row=2,
                                                                                                                  column=0,
                                                                                                                  sticky="e",
                                                                                                                  padx=5)
    entry_R = tk.Entry(grade_frame, width=5, font=("Arial", 12), justify="center", bg=colors["entry_bg"],
                       fg=colors["entry_fg"], insertbackground=colors["cursor"])
    entry_R.insert(0, "0");
    entry_R.grid(row=2, column=1, padx=10, pady=2)

    label_S = tk.Label(grade_frame, text="Коэфф. S = 1.00", font=("Arial", 10), bg=colors["accent"], fg=colors["text"])
    label_S.grid(row=3, column=0, columnspan=2, pady=(10, 0))
    label_FinalGrade = tk.Label(grade_frame, text="Оценка: 5", font=("Arial", 22, "bold"), bg=colors["accent"],
                                fg="#27AE60")
    label_FinalGrade.grid(row=4, column=0, columnspan=2, pady=(0, 10))

    def recalculate_grade(*args):
        try:
            E_val = int(entry_E.get())
        except ValueError:
            E_val = 0
        try:
            R_val = int(entry_R.get())
        except ValueError:
            R_val = 0

        S = round(1 - ((Q * E_val) + (W * R_val)) / L, 4)
        if S >= 1:
            final_grade = "5"; color = "#27AE60"
        elif 0.8 <= S < 1:
            final_grade = "4"; color = "#2980B9"
        elif 0.5 <= S < 0.8:
            final_grade = "3"; color = "#F39C12"
        else:
            final_grade = "2"; color = "#E74C3C"
        label_S.config(text=f"Коэфф. S = {S:.2f}")
        label_FinalGrade.config(text=f"Оценка: {final_grade}", fg=color)

    entry_E.bind("<KeyRelease>", recalculate_grade)
    entry_R.bind("<KeyRelease>", recalculate_grade)

    def go_back():
        process_window.destroy()
        previous_window.deiconify()

    process_window.protocol("WM_DELETE_WINDOW", go_back)

    # --- АЛГОРИТМ ПРОВЕРКИ ---
    def check_student_work():
        dictation_text = student_text_display.get("1.0", "end-1c").strip()
        task2_text = task2_text_display.get("1.0", "end-1c").strip()
        ref_text = original_text.strip()

        student_text_display.tag_remove("lt_highlight", "1.0", tk.END)
        student_text_display.tag_remove("diff_highlight", "1.0", tk.END)
        task2_text_display.tag_remove("lt_highlight", "1.0", tk.END)
        for t in (col1_text, col2_text, col3_text):
            t.tag_remove("lt_highlight", "1.0", tk.END)
            t.tag_remove("grammar_error", "1.0", tk.END)

        bg_wait = "#4A3B1C" if current_theme == "dark" else "#FEF9E7"
        bg_success = "#1E392A" if current_theme == "dark" else "#EAFAF1"
        bg_error = "#4A1C1C" if current_theme == "dark" else "#FDEDEC"

        error_display.config(state="normal")
        error_display.delete("1.0", tk.END)
        error_display.insert(tk.END, "Выполняется проверка диктанта и грамматики...\n\n")
        error_display.config(bg=bg_wait)
        process_window.update()

        error_count = 0
        light_error_count = 0
        report = ""

        # =======================================================
        # ЧАСТЬ 1: ПРОВЕРКА ДИКТАНТА (Сверка с эталоном)
        # =======================================================
        report += "--- 📝 ПРОВЕРКА ДИКТАНТА ---\n"
        if not dictation_text:
            report += "⚠️ Текст диктанта пуст.\n"
        else:
            matcher = difflib.SequenceMatcher(None, ref_text, dictation_text)
            has_diff_errors = False
            forgiven_period_count = 0
            punct_error_count = 0
            seen_misspelled_words = set()
            PUNCTUATION_CHARS = ".,:;!?-—\"«»'() "

            for tag, i1, i2, j1, j2 in matcher.get_opcodes():
                if tag == 'equal': continue
                expected = ref_text[i1:i2]
                written = dictation_text[j1:j2]
                if tag == 'replace':
                    while expected and written and expected[0] == written[0]:
                        expected = expected[1:];
                        written = written[1:];
                        i1 += 1;
                        j1 += 1
                    while expected and written and expected[-1] == written[-1]:
                        expected = expected[:-1];
                        written = written[:-1];
                        i2 -= 1;
                        j2 -= 1
                    if not expected and not written: continue
                    if not expected:
                        tag = 'insert'
                    elif not written:
                        tag = 'delete'

                expected_clean, written_clean = expected.strip(), written.strip()
                if not expected_clean and not written_clean: continue

                is_rule_handled = False
                if selected_work_type == "Контрольный диктант":
                    if expected_clean == '.' and written_clean == '':
                        remainder = dictation_text[j2:]
                        next_letter = next((char for char in remainder if char.isalpha()), None)
                        if next_letter and next_letter.isupper():
                            if forgiven_period_count < 1:
                                report += f"ℹ️ Прощена точка: следующее слово с Заглавной («{next_letter}...»)\n"
                                forgiven_period_count += 1;
                                continue

                    is_expected_punct = all(c in PUNCTUATION_CHARS for c in expected_clean)
                    is_written_punct = all(c in PUNCTUATION_CHARS for c in written_clean)

                    if is_expected_punct and is_written_punct:
                        has_diff_errors = True
                        start_idx = f"1.0 + {j1} chars"
                        end_idx = f"{start_idx} + 1 chars" if tag == 'delete' else f"1.0 + {j2} chars"
                        punct_error_count += 1
                        if punct_error_count % 2 == 1:
                            report += f"ℹ️ Пунктуация (1/2): расхождение в «{expected_clean or written_clean}»\n"
                        else:
                            report += f"❌ Пунктуация (2/2): расхождение в «{expected_clean or written_clean}» (+1 грубая)\n";
                            error_count += 1
                        student_text_display.tag_add("diff_highlight", start_idx, end_idx)
                        is_rule_handled = True

                    if not is_rule_handled and tag == 'insert' and len(written_clean) == 1 and written_clean.isalpha():
                        prev_char = dictation_text[j1 - 1].lower() if j1 > 0 else ""
                        next_char = dictation_text[j2].lower() if j2 < len(dictation_text) else ""
                        if written_clean.lower() == prev_char or written_clean.lower() == next_char:
                            has_diff_errors = True
                            report += f"ℹ️ Описка (легкая): случайное удвоение буквы «{written_clean}»\n"
                            light_error_count += 1
                            student_text_display.tag_add("diff_highlight", f"1.0 + {j1} chars", f"1.0 + {j2} chars")
                            is_rule_handled = True

                    if not is_rule_handled and tag == 'delete' and expected_clean.isalpha():
                        was_started = i1 > 0 and ref_text[i1 - 1].isalpha()
                        is_at_end = i2 == len(ref_text) or not ref_text[i2].isalpha()
                        if was_started and is_at_end:
                            has_diff_errors = True
                            report += f"ℹ️ Недописанное слово: пропущено окончание «{expected_clean}»\n"
                            light_error_count += 1
                            student_text_display.tag_add("diff_highlight", f"1.0 + {j1} chars", f"1.0 + {j1 + 1} chars")
                            is_rule_handled = True

                    if not is_rule_handled and tag == 'insert' and written_clean.isalpha():
                        left = j1 - 1
                        while left > 0 and not dictation_text[left].isalpha(): left -= 1
                        right_boundary = left + 1
                        while left > 0 and dictation_text[left - 1].isalpha(): left -= 1
                        prev_word = dictation_text[left:right_boundary].lower()
                        if written_clean.lower() == prev_word:
                            has_diff_errors = True
                            report += f"ℹ️ Повтор слова: слово «{written_clean}» написано дважды\n"
                            light_error_count += 1
                            student_text_display.tag_add("diff_highlight", f"1.0 + {j1} chars", f"1.0 + {j2} chars")
                            is_rule_handled = True

                if is_rule_handled: continue

                has_diff_errors = True
                start_idx, end_idx = f"1.0 + {j1} chars", f"1.0 + {j2} chars"
                ref_word = ""
                if expected_clean:
                    l, r = i1, i2
                    while l > 0 and ref_text[l - 1].isalpha(): l -= 1
                    while r < len(ref_text) and ref_text[r].isalpha(): r += 1
                    ref_word = ref_text[l:r].lower()

                is_repeated_error = False
                if selected_work_type == "Контрольный диктант" and ref_word and " " not in expected_clean and " " not in written_clean:
                    if ref_word in seen_misspelled_words:
                        is_repeated_error = True
                    else:
                        seen_misspelled_words.add(ref_word)

                if is_repeated_error:
                    report += f"ℹ️ Повторная ошибка в слове «{ref_word}»\n"
                    student_text_display.tag_add("diff_highlight", start_idx, end_idx)
                else:
                    if tag == 'replace':
                        report += f"❌ Замена: ожидалось «{expected_clean}», а написано «{written_clean}»\n";
                        error_count += 1
                    elif tag == 'insert':
                        report += f"❌ Лишнее: добавлено «{written_clean}»\n";
                        error_count += 1
                    elif tag == 'delete':
                        report += f"❌ Пропуск: не хватает «{expected_clean}»\n";
                        end_idx = f"{start_idx} + 1 chars";
                        error_count += 1
                    student_text_display.tag_add("diff_highlight", start_idx, end_idx)

            if not has_diff_errors: report += "✅ Совпадает с эталоном!\n"

        # =======================================================
        # ЧАСТЬ 2: ПРОВЕРКА ГРАММАТИЧЕСКОГО ЗАДАНИЯ 1 (Матрица родов)
        # =======================================================
        report += "\n--- 📚 ГРАММАТИЧЕСКОЕ ЗАДАНИЕ 1 (Рода) ---\n"

        def parse_gender_from_header(h):
            h = h.lower()
            if any(x in h for x in ['ж', 'жен']): return 'femn'
            if any(x in h for x in ['м', 'муж']): return 'masc'
            if any(x in h for x in ['с', 'ср']): return 'neut'
            return None

        columns_data = [
            (header1.get().strip(), col1_text),
            (header2.get().strip(), col2_text),
            (header3.get().strip(), col3_text)
        ]

        found_any_words = False
        gender_errors_in_matrix = False
        for i, (head_val, col_widget) in enumerate(columns_data):
            expected_g = parse_gender_from_header(head_val)
            content = col_widget.get("1.0", "end-1c").strip()
            if not content: continue
            found_any_words = True
            if not expected_g: continue
            for match in re.finditer(r'[а-яА-ЯёЁ]+', content):
                word = match.group()
                if len(word) <= 1: continue
                parsed = morph.parse(word)[0]
                word_gender = parsed.normalized.tag.gender
                if word_gender and word_gender != expected_g:
                    col_widget.tag_add("grammar_error", f"1.0 + {match.start()} chars", f"1.0 + {match.end()} chars")
                    gender_errors_in_matrix = True

        if found_any_words and not gender_errors_in_matrix:
            report += "✅ Слова распределены по родам верно!\n"
        elif not found_any_words:
            report += "⚠️ Задание 1 пусто.\n"
        else:
            report += "⚠️ Есть ошибки в определении рода (подсвечены красным в таблице).\n"

        # =======================================================
        # ЧАСТЬ 3: LanguageTool
        # =======================================================
        report += "\n--- 🔍 ПОМОЩНИК: ГРАММАТИКА И ОПЕЧАТКИ ---\n"

        def check_lt(text, display_widget, widget_name, ignore_caps=False):
            if not text: return ""
            res = f"[{widget_name}]:\n"
            try:
                response = requests.post("https://api.languagetoolplus.com/v2/check",
                                         data={"text": text, "language": "ru"})
                matches = response.json().get("matches", [])
                if ignore_caps: matches = [m for m in matches if
                                           m.get('rule', {}).get('id') != 'UPPERCASE_SENTENCE_START']
                if not matches:
                    res += "✅ Ошибок не найдено.\n"
                else:
                    for i, match in enumerate(matches):
                        offset, length = match['offset'], match['length']
                        display_widget.tag_add("lt_highlight", f"1.0 + {offset} chars",
                                               f"1.0 + {offset + length} chars")
                        bad_word = text[offset: offset + length]
                        sug = ", ".join([s.get('value') for s in match.get('replacements', [])[:5]])
                        res += f"  ⚠️ {i + 1}) «{bad_word}» — {match.get('message', '')}\n"
                        if sug: res += f"     Предложения: {sug}\n"
            except:
                res += "⚠️ Ошибка сети LanguageTool.\n"
            return res

        report += check_lt(dictation_text, student_text_display, "Диктант")
        report += check_lt(col1_text.get("1.0", "end-1c"), col1_text, "Столбец 1 (Задание 1)", ignore_caps=True)
        report += check_lt(col2_text.get("1.0", "end-1c"), col2_text, "Столбец 2 (Задание 1)", ignore_caps=True)
        report += check_lt(col3_text.get("1.0", "end-1c"), col3_text, "Столбец 3 (Задание 1)", ignore_caps=True)
        report += check_lt(task2_text, task2_text_display, "Задание 2 (Орфография)", ignore_caps=True)

        # === ЗАВЕРШЕНИЕ ===
        error_display.delete("1.0", tk.END)
        error_display.insert(tk.END, report)

        if error_count == 0 and light_error_count == 0:
            error_display.config(bg=bg_success)
        else:
            error_display.config(bg=bg_error)

        entry_E.delete(0, tk.END);
        entry_E.insert(0, str(error_count))
        entry_R.delete(0, tk.END);
        entry_R.insert(0, str(light_error_count))
        recalculate_grade()
        error_display.config(state="disabled")

    tk.Button(buttons_frame, text="⬅ Отменить и вернуться", font=("Arial", 12, "bold"), bg=colors["accent"],
              fg=colors["text"], command=go_back, cursor="hand2").pack(side="left", ipady=5, ipadx=10)
    tk.Button(buttons_frame, text="✅ Проверить работу", font=("Arial", 14, "bold"), bg="#F39C12", fg="white",
              cursor="hand2", command=check_student_work).pack(side="right", ipady=5, ipadx=10)


# --- ЛОГИКА ЗАГРУЗОЧНОГО ЭКРАНА ---
def update_progress(value=0):
    if value <= 100:
        progress_bar['value'] = value
        percent_label.config(text=f"{value}%")
        if value == 10:
            loading_label.config(text="Чтение настроек конфигурации...")
            splash_root.update();
            load_settings()
        elif value == 30:
            loading_label.config(text="Проверка структуры базы данных...")
            splash_root.update();
            check_and_create_db()
        elif value == 50:
            loading_label.config(text="Подгрузка словарей Pymorphy3 (может занять время)...")
            splash_root.update();
            init_pymorphy()
        elif value == 80:
            loading_label.config(text="Проверка соединения с LanguageTool...")
            splash_root.update();
            check_network()
        elif value == 85 and not is_online:
            loading_label.config(text="⚠️ Нет сети: грамматика будет отключена!", fg="#E74C3C")
        elif value == 95:
            loading_label.config(text="Запуск интерфейса...", fg="#BDC3C7")
        splash_root.after(20, update_progress, value + 1)
    else:
        open_main_app(splash_root)


# --- ЗАГРУЗОЧНЫЙ ЭКРАН (СТАРТ ПРОГРАММЫ) ---
load_settings()
splash_root = tk.Tk()
splash_root.overrideredirect(True)
splash_width = 500;
splash_height = 300
x_coordinate = int((splash_root.winfo_screenwidth() / 2) - (splash_width / 2))
y_coordinate = int((splash_root.winfo_screenheight() / 2) - (splash_height / 2))
splash_root.geometry(f"{splash_width}x{splash_height}+{x_coordinate}+{y_coordinate}")
splash_root.configure(bg="#2C3E50")

tk.Label(splash_root, text="Добро пожаловать в АСПШД", font=("Arial", 20, "bold"), bg="#2C3E50", fg="white").pack(
    pady=(70, 20))
loading_label = tk.Label(splash_root, text="Запуск...", font=("Arial", 10), bg="#2C3E50", fg="#BDC3C7")
loading_label.pack()
percent_label = tk.Label(splash_root, text="0%", font=("Arial", 10, "bold"), bg="#2C3E50", fg="white")
percent_label.pack(pady=(5, 5))

style = ttk.Style()
style.theme_use('clam')
style.configure("TProgressbar", thickness=10, background="#27AE60")
progress_bar = ttk.Progressbar(splash_root, style="TProgressbar", orient="horizontal", length=400, mode="determinate")
progress_bar.pack(pady=(0, 20))

update_progress()
splash_root.mainloop()
