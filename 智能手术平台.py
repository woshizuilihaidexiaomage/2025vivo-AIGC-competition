import tkinter as tk
from tkinter import ttk
import time
import sqlite3
import random
import tkinter.messagebox as messagebox
from PIL import Image, ImageTk
import numpy as np
import requests
import uuid
import string
import hmac
import base64
import urllib.parse
from tkinter import PanedWindow
import tkinter.simpledialog
import nibabel as nib
import skimage.exposure
import matplotlib.pyplot as plt
from io import BytesIO
import os
import cv2
import numpy as np
from PIL import ImageFont, ImageDraw, Image, ImageTk
import mediapipe as mp
try:
    from ultralytics import YOLO
    yolo_model = YOLO("best.pt")
    yolo_person_model = YOLO("yolo11n.pt")
    yolo_pose_model = YOLO("yolo11n-pose.pt")
except Exception as e:
    yolo_model = None
    yolo_person_model = None
    yolo_pose_model = None
    print("YOLO模型加载失败：", e)
# 加载中文字体
try:
    font = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 24)
except Exception:
    font = None

app_id = "2025938832"
app_key = "GKUFiZlDryuaVcbP"
def gen_nonce(length=8):
    chars = string.ascii_lowercase + string.digits
    return ''.join([random.choice(chars) for _ in range(length)])
def gen_canonical_query_string(params):
    if params:
        escape_uri = urllib.parse.quote
        raw = []
        for k in sorted(params.keys()):
            tmp_tuple = (escape_uri(k), escape_uri(str(params[k])))
            raw.append(tmp_tuple)
        s = "&".join("=".join(kv) for kv in raw)
        return s
    else:
        return ''
def gen_signature(app_secret, signing_string):
    bytes_secret = app_secret.encode('utf-8')
    hash_obj = hmac.new(bytes_secret, signing_string, digestmod='sha256')
    bytes_sig = base64.b64encode(hash_obj.digest())
    signature = str(bytes_sig, encoding='utf-8')
    return signature
def gen_sign_headers(app_id, app_key, method, uri, query):
    method = str(method).upper()
    timestamp = str(int(time.time()))
    nonce = gen_nonce()
    canonical_query_string = gen_canonical_query_string(query)
    signed_headers_string = f'x-ai-gateway-app-id:{app_id}\nx-ai-gateway-timestamp:{timestamp}\nx-ai-gateway-nonce:{nonce}'
    signing_string = f'{method}\n{uri}\n{canonical_query_string}\n{app_id}\n{timestamp}\n{signed_headers_string}'
    signature = gen_signature(app_key, signing_string.encode('utf-8'))
    return {
        'X-AI-GATEWAY-APP-ID': app_id,
        'X-AI-GATEWAY-TIMESTAMP': timestamp,
        'X-AI-GATEWAY-NONCE': nonce,
        'X-AI-GATEWAY-SIGNED-HEADERS': "x-ai-gateway-app-id;x-ai-gateway-timestamp;x-ai-gateway-nonce",
        'X-AI-GATEWAY-SIGNATURE': signature
    }
def blue_llm_ask(messages, session_id):
    method = "POST"
    uri = "/vivogpt/completions"
    request_id = str(uuid.uuid4())
    query = {"requestId": request_id}
    url = f"http://api-ai.vivo.com.cn/vivogpt/completions?requestId={request_id}"
    headers = gen_sign_headers(app_id, app_key, method, uri, query)
    headers["Content-Type"] = "application/json"
    data = {
        "model": "vivo-BlueLM-TB-Pro",
        "sessionId": session_id,
        "messages": messages
    }
    try:
        resp = requests.post(url, headers=headers, json=data, timeout=30)
        print("API返回：", resp.text)  # 调试用
        if resp.status_code == 200:
            resp_json = resp.json()
            # 适配vivo BlueLM返回格式
            reply = resp_json.get("data", {}).get("content", "[无回复内容]")
            return reply
        else:
            return f"[请求失败] 状态码: {resp.status_code}, 内容: {resp.text}"
    except Exception as e:
        return f"[请求异常] {e}"

# 创建主窗口
root = tk.Tk()
root.title("智心方舟——多模态数据融合智能手术平台")
root.geometry("800x800")

# 添加大标题
title_label = tk.Label(root, text="多模态数据融合智能手术平台", font=("微软雅黑", 24, "bold"))
title_label.grid(row=0, column=0, columnspan=2, pady=(20, 10), sticky="n")

# 定义模块名称
modules = [
    "手术信息",
    "多模态实时手术监控",
    "多模态术前影像分析",
    "多模态术中导航系统",
    "多模态术后生命体征监管",
    "蓝心大模型自助问答",
    "智能手术室排班调度系统",
    "智能病理筛查系统"
]

# 绿色背景色
frame_bg = "#90ee90"  # 浅绿色
label_bg = "#90ee90"

# 数据库初始化
conn = sqlite3.connect('surgery_info.db')
cursor = conn.cursor()
cursor.execute('''
    CREATE TABLE IF NOT EXISTS surgery_info (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        surgery_type TEXT,
        surgery_time TEXT,
        doctor TEXT,
        disease TEXT
    )
''')
conn.commit()

# 随机生成20个主刀医生名字
surgeon_names = [f"医生{str(i+1).zfill(2)}" for i in range(20)]
# 为混合手术室增加10名专属医生
hybrid_surgeons = [f"混合医生{str(i+1).zfill(2)}" for i in range(10)]
surgeon_names_all = surgeon_names + hybrid_surgeons
# 手术室类型列表
room_types = [
    "普通外科手术室", "心脏外科手术室", "神经外科手术室", "骨科手术室", "妇产科手术室",
    "眼科手术室", "耳鼻喉科手术室", "急诊手术室", "日间手术室", "介入放射学手术室", "混合手术室"
]
# 随机分配医生到手术室类型，混合手术室有10名专属医生
random.shuffle(surgeon_names)
surgeons_per_room = {}
idx = 0
for room in room_types:
    if room == "混合手术室":
        surgeons_per_room[room] = hybrid_surgeons
    else:
        count = 2
        surgeons_per_room[room] = surgeon_names[idx:idx+count]
        idx += count

# 数据库初始化，强制删除旧表再新建
cursor.execute("DROP TABLE IF EXISTS schedule_info")
conn.commit()
conn.execute('''
    CREATE TABLE IF NOT EXISTS schedule_info (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_type TEXT,
        room_no INTEGER,
        time_slot TEXT,
        surgeon TEXT
    )
''')
conn.commit()

# 时间段列表（每小时一段）
time_slots = [f"{str(h).zfill(2)}:00-{str(h+1).zfill(2)}:00" for h in range(24)]

# 创建2列4行的网格布局（从第1行开始）
frames_labels = []  # 新增：保存所有frame和label及模块名
for i, module in enumerate(modules):
    frame = tk.Frame(root, borderwidth=2, relief="groove", bg=frame_bg)
    frame.grid(row=1 + i//2, column=i%2, padx=20, pady=20, sticky="nsew")
    label = tk.Label(frame, text=module, font=("微软雅黑", 16), bg=label_bg)
    label.pack(expand=True, fill="both")
    frames_labels.append((module, frame, label))  # 新增：保存
    # 如果是手术信息模块，绑定点击事件
    if module == "手术信息":
        def open_surgery_info_window(event=None):
            win = tk.Toplevel(root)
            win.title("手术信息管理")
            win.geometry("800x500")
            fields = ["病人姓名", "手术类型", "手术时间", "主刀医生", "病症"]
            entries = {}

            # 左侧：标签和输入框纵向排列
            for idx, field in enumerate(fields):
                tk.Label(win, text=field, font=("微软雅黑", 12), anchor="w", width=10).grid(row=idx, column=0, padx=10, pady=8, sticky="w")
                entry = tk.Entry(win, font=("微软雅黑", 12), width=30, justify='left')
                entry.grid(row=idx, column=1, padx=10, pady=8, sticky="w")
                entries[field] = entry

            # 信息列表在下方横跨三列
            listbox = tk.Listbox(win, font=("微软雅黑", 12), width=90)
            listbox.grid(row=len(fields), column=0, columnspan=3, padx=10, pady=15, sticky="ew")

            # 先定义功能函数
            def refresh_list():
                listbox.delete(0, tk.END)
                cursor.execute("SELECT * FROM surgery_info")
                for row in cursor.fetchall():
                    listbox.insert(tk.END, f"ID:{row[0]} | 姓名:{row[1]} | 类型:{row[2]} | 时间:{row[3]} | 医生:{row[4]} | 病症:{row[5]}")

            def add_record():
                values = [entries[f].get() for f in fields]
                if all(values):
                    cursor.execute("INSERT INTO surgery_info (name, surgery_type, surgery_time, doctor, disease) VALUES (?, ?, ?, ?, ?)", values)
                    refresh_list()

            def delete_record():
                sel = listbox.curselection()
                if sel:
                    item = listbox.get(sel[0])
                    id_ = int(item.split('|')[0].replace('ID:', '').strip())
                    cursor.execute("DELETE FROM surgery_info WHERE id=?", (id_,))
                    refresh_list()

            def update_record():
                sel = listbox.curselection()
                if sel:
                    item = listbox.get(sel[0])
                    id_ = int(item.split('|')[0].replace('ID:', '').strip())
                    values = [entries[f].get() for f in fields]
                    if all(values):
                        cursor.execute("UPDATE surgery_info SET name=?, surgery_type=?, surgery_time=?, doctor=?, disease=? WHERE id=?", (*values, id_))
                        refresh_list()
            def view_records():
                refresh_list()

            def on_listbox_select(event):
                sel = listbox.curselection()
                if sel:
                    item = listbox.get(sel[0])
                    parts = item.split('|')
                    for i, f in enumerate(fields):
                        entries[f].delete(0, tk.END)
                        entries[f].insert(0, parts[i+1].split(':')[1].strip())
            listbox.bind('<<ListboxSelect>>', on_listbox_select)

            refresh_list()

            # 再创建按钮（此时command引用的函数都已定义）
            btn_frame = tk.Frame(win)
            btn_frame.grid(row=0, column=2, rowspan=len(fields), padx=20, pady=10, sticky="n")
            tk.Button(btn_frame, text="增加", width=10, font=("微软雅黑", 12), command=add_record).pack(pady=8)
            tk.Button(btn_frame, text="删除", width=10, font=("微软雅黑", 12), command=delete_record).pack(pady=8)
            tk.Button(btn_frame, text="修改", width=10, font=("微软雅黑", 12), command=update_record).pack(pady=8)
            tk.Button(btn_frame, text="查看", width=10, font=("微软雅黑", 12), command=view_records).pack(pady=8)
        frame.bind("<Button-1>", open_surgery_info_window)
        label.bind("<Button-1>", open_surgery_info_window)
    # 智能手术室排班调度系统弹窗绑定
    if module == "智能手术室排班调度系统":
        def open_schedule_window(event=None):
            win = tk.Toplevel(root)
            win.title("智能手术室排班调度系统")
            win.geometry("1100x650")
            # 字段标签左对齐
            tk.Label(win, text="手术室类型", font=("微软雅黑", 12), anchor="w", width=10).grid(row=0, column=0, padx=10, pady=10, sticky="w")
            room_type_var = tk.StringVar()
            room_type_cb = ttk.Combobox(win, textvariable=room_type_var, values=room_types, font=("微软雅黑", 12), state="readonly", width=25)
            room_type_cb.grid(row=0, column=1, padx=10, pady=10, sticky="w")
            room_type_cb.current(0)

            tk.Label(win, text="手术室编号", font=("微软雅黑", 12), anchor="w", width=10).grid(row=1, column=0, padx=10, pady=10, sticky="w")
            room_no_var = tk.StringVar()
            room_no_cb = ttk.Combobox(win, textvariable=room_no_var, values=["1", "2"], font=("微软雅黑", 12), state="readonly", width=25)
            room_no_cb.grid(row=1, column=1, padx=10, pady=10, sticky="w")
            room_no_cb.current(0)

            tk.Label(win, text="时间段", font=("微软雅黑", 12), anchor="w", width=10).grid(row=2, column=0, padx=10, pady=10, sticky="w")
            time_slot_var = tk.StringVar()
            time_slots = [f"{str(h).zfill(2)}:00-{str(h+1).zfill(2)}:00" for h in range(24)]
            time_slot_cb = ttk.Combobox(win, textvariable=time_slot_var, values=time_slots, font=("微软雅黑", 12), state="readonly", width=25)
            time_slot_cb.grid(row=2, column=1, padx=10, pady=10, sticky="w")
            time_slot_cb.current(0)
            tk.Label(win, text="主刀医生", font=("微软雅黑", 12), anchor="w", width=10).grid(row=3, column=0, padx=10, pady=10, sticky="w")
            surgeon_var = tk.StringVar()
            surgeon_cb = ttk.Combobox(win, textvariable=surgeon_var, values=surgeons_per_room[room_types[0]], font=("微软雅黑", 12), state="readonly", width=25)
            surgeon_cb.grid(row=3, column=1, padx=10, pady=10, sticky="w")
            surgeon_cb.current(0)
            # 获取可用医生
            def get_available_surgeons(room_type, time_slot, room_no):
                all_surgeons = surgeons_per_room.get(room_type, [])
                cursor.execute("SELECT surgeon FROM schedule_info WHERE room_type=? AND time_slot=? AND room_no=?", (room_type, time_slot, room_no))
                used = [row[0] for row in cursor.fetchall()]
                return [s for s in all_surgeons if s not in used]

            # 刷新主刀医生下拉
            def refresh_surgeon_cb(*args):
                surgeons = get_available_surgeons(room_type_var.get(), time_slot_var.get(), room_no_var.get())
                surgeon_cb["values"] = surgeons
                if surgeons:
                    surgeon_var.set(surgeons[0])
                else:
                    surgeon_var.set("")

            # 信息列表
            listbox = tk.Listbox(win, font=("微软雅黑", 12), width=100)
            listbox.grid(row=5, column=0, columnspan=4, padx=10, pady=10, sticky="ew")

            # 生成22个手术室，格式为 (手术室类型, 编号)
            room_map = []
            for room_type in room_types:
                for i in range(1, 3):
                    room_map.append((room_type, i))
            # 地图Frame
            map_frame = tk.Frame(win)
            map_frame.grid(row=6, column=0, columnspan=4, pady=10)
            # 横向滚动条
            map_canvas = tk.Canvas(map_frame, width=1000, height=90)
            h_scroll = tk.Scrollbar(map_frame, orient='horizontal', command=map_canvas.xview)
            map_canvas.configure(xscrollcommand=h_scroll.set)
            map_canvas.pack(side='top', fill='x', expand=True)
            h_scroll.pack(side='bottom', fill='x')
            inner_map = tk.Frame(map_canvas)
            map_canvas.create_window((0, 0), window=inner_map, anchor='nw')
            room_labels = []
            for idx, (room_type, num) in enumerate(room_map):
                row = idx // 11
                col = idx % 11
                label = tk.Label(
                    inner_map,
                    text=f"{room_type}-{num}",
                    font=("微软雅黑", 10),
                    width=16,
                    height=2,
                    relief="groove",
                    bg="#f0f0f0"
                )
                label.grid(row=row, column=col, padx=2, pady=2)
                room_labels.append(label)
            def update_map_canvas(event=None):
                map_canvas.configure(scrollregion=map_canvas.bbox('all'))
            inner_map.bind('<Configure>', update_map_canvas)

            # 刷新地图颜色，支持高亮选中类型+编号
            def refresh_map(highlight_type=None, highlight_no=None):
                cursor.execute("SELECT room_type, room_no FROM schedule_info WHERE time_slot=?", (time_slot_var.get(),))
                used_rooms = [(row[0], row[1]) for row in cursor.fetchall()]
                for idx, (room_type, num) in enumerate(room_map):
                    if highlight_type and highlight_no and room_type == highlight_type and str(num) == str(highlight_no):
                        room_labels[idx].config(bg="#FFA500")  # 橙色高亮
                    elif (room_type, num) in [(rt, int(rn)) for rt, rn in used_rooms]:
                        room_labels[idx].config(bg="#90ee90")  # 绿色
                    else:
                        room_labels[idx].config(bg="#f0f0f0")  # 默认色
            # 功能函数
            def refresh_list():
                listbox.delete(0, tk.END)
                cursor.execute("SELECT * FROM schedule_info")
                for row in cursor.fetchall():
                    listbox.insert(tk.END, f"ID:{row[0]} | 手术室类型:{row[1]} | 编号:{row[2]} | 时间段:{row[3]} | 主刀医生:{row[4]}")
                refresh_map()
            def add_record():
                values = [room_type_var.get(), room_no_var.get(), time_slot_var.get(), surgeon_var.get()]
                if all(values):
                    # 检查该医生在该时间段是否已排班
                    cursor.execute(
                        "SELECT COUNT(*) FROM schedule_info WHERE time_slot=? AND surgeon=?",
                        (time_slot_var.get(), surgeon_var.get())
                    )
                    if cursor.fetchone()[0] > 0:
                        messagebox.showwarning("排班冲突", "该医生在该时间段已被安排到其他手术室！")
                        return
                    cursor.execute("INSERT INTO schedule_info (room_type, room_no, time_slot, surgeon) VALUES (?, ?, ?, ?)", values)
                    conn.commit()
                    refresh_list()
                    refresh_surgeon_cb()
            def delete_record():
                sel = listbox.curselection()
                if sel:
                    item = listbox.get(sel[0])
                    id_ = int(item.split('|')[0].replace('ID:', '').strip())
                    cursor.execute("DELETE FROM schedule_info WHERE id=?", (id_,))
                    conn.commit()
                    refresh_list()
                    refresh_surgeon_cb()
            def update_record():
                sel = listbox.curselection()
                if sel:
                    item = listbox.get(sel[0])
                    id_ = int(item.split('|')[0].replace('ID:', '').strip())
                    values = [room_type_var.get(), room_no_var.get(), time_slot_var.get(), surgeon_var.get()]
                    if all(values):
                        # 检查该医生在该时间段是否已排班（排除本条记录）
                        cursor.execute(
                            "SELECT COUNT(*) FROM schedule_info WHERE time_slot=? AND surgeon=? AND id<>?",
                            (time_slot_var.get(), surgeon_var.get(), id_)
                        )
                        if cursor.fetchone()[0] > 0:
                            messagebox.showwarning("排班冲突", "该医生在该时间段已被安排到其他手术室！")
                            return
                        cursor.execute("UPDATE schedule_info SET room_type=?, room_no=?, time_slot=?, surgeon=? WHERE id=?", (*values, id_))
                        conn.commit()
                        refresh_list()
                        refresh_surgeon_cb()
            def view_records():
                refresh_list()
            # 列表点击填充输入框并高亮地图
            def on_listbox_select(event):
                sel = listbox.curselection()
                if sel:
                    item = listbox.get(sel[0])
                    parts = item.split('|')
                    room_type = parts[1].split(':')[1].strip()
                    room_no = parts[2].split(':')[1].strip()
                    time_slot = parts[3].split(':')[1].strip()
                    surgeon = parts[4].split(':')[1].strip()
                    room_type_var.set(room_type)
                    room_no_var.set(room_no)
                    time_slot_var.set(time_slot)
                    surgeon_var.set(surgeon)
                    refresh_surgeon_cb()
                    refresh_map(highlight_type=room_type, highlight_no=room_no)
            listbox.bind('<<ListboxSelect>>', on_listbox_select)
            # 按钮纵向排列，右对齐
            btn_frame = tk.Frame(win)
            btn_frame.grid(row=0, column=4, rowspan=4, padx=20, pady=10, sticky="ne")
            tk.Button(btn_frame, text="增加", width=10, font=("微软雅黑", 12), command=add_record).pack(pady=8)
            tk.Button(btn_frame, text="删除", width=10, font=("微软雅黑", 12), command=delete_record).pack(pady=8)
            tk.Button(btn_frame, text="修改", width=10, font=("微软雅黑", 12), command=update_record).pack(pady=8)
            tk.Button(btn_frame, text="查看", width=10, font=("微软雅黑", 12), command=view_records).pack(pady=8)
            # 绑定下拉事件
            room_type_cb.bind("<<ComboboxSelected>>", lambda e: [refresh_surgeon_cb(), refresh_map()])
            room_no_cb.bind("<<ComboboxSelected>>", lambda e: [refresh_surgeon_cb(), refresh_map()])
            time_slot_cb.bind("<<ComboboxSelected>>", lambda e: [refresh_surgeon_cb(), refresh_map()])
            # 保证每次弹窗打开时都自动刷新列表，显示所有历史排班数据
            refresh_list()
        frame.bind("<Button-1>", open_schedule_window)
        label.bind("<Button-1>", open_schedule_window)
    # 实时手术监控模块弹窗绑定
    if module == "多模态实时手术监控":
        def open_monitor_window(event=None):
            def draw_chinese_text(img, text, pos, color=(255,0,0)):
                if font is None:
                    return img
                img_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
                draw = ImageDraw.Draw(img_pil)
                draw.text(pos, text, font=font, fill=color)
                return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
            import mediapipe as mp
            mp_hands = mp.solutions.hands
            hands = mp_hands.Hands(static_image_mode=False, max_num_hands=2, min_detection_confidence=0.5)
            def count_fingers(hand_landmarks):
                finger_tips = [4, 8, 12, 16, 20]
                count = 0
                # 大拇指
                if hand_landmarks.landmark[finger_tips[0]].x < hand_landmarks.landmark[finger_tips[0] - 1].x:
                    count += 1
                for tip in finger_tips[1:]:
                    if hand_landmarks.landmark[tip].y < hand_landmarks.landmark[tip - 2].y:
                        count += 1
                return count
            win = tk.Toplevel(root)
            win.title("多模态实时手术监控")
            win.geometry("900x700")
            # 顶部大标题
            title_label = tk.Label(win, text="实时手术室监控大屏", font=("微软雅黑", 22, "bold"))
            title_label.pack(pady=(25, 10))
            # 右上角当前时间
            time_label = tk.Label(win, font=("微软雅黑", 13))
            time_label.place(relx=0.98, rely=0.04, anchor="ne")
            def update_time():
                import time as _time
                current_time = _time.strftime("%Y-%m-%d %H:%M:%S")
                time_label.config(text=f"当前时间：{current_time}")
                win.after(1000, update_time)
            update_time()
            # 居中放置三个摄像头容器框及小标题
            cam_frame = tk.Frame(win)
            cam_frame.pack(pady=40)
            cam_titles = ["手术室医护人数监控", "手术室医护姿势监控", "手术室器械追踪监控"]
            for i in range(3):
                title = tk.Label(cam_frame, text=cam_titles[i], font=("微软雅黑", 13, "bold"))
                title.grid(row=0, column=i, padx=30, pady=(0, 8))
            cam_boxes = []
            cam_labels = []
            for i in range(3):
                box = tk.Frame(cam_frame, width=220, height=180, relief="groove", bd=2)
                box.grid(row=1, column=i, padx=30)
                box.pack_propagate(False)
                # 新增：每个box添加Label用于显示画面
                video_label = tk.Label(box, bg="#000000")
                video_label.pack(expand=True, fill="both")
                cam_labels.append(video_label)
                btn = tk.Button(box, text=f"打开/关闭摄像头{i+1}", font=("微软雅黑", 12), width=18)
                btn.place(relx=0.5, rely=0.9, anchor="center")
                cam_boxes.append(box)
            # 人数检测摄像头控制（第一个）
            person_cam_running = [False]
            import threading
            def toggle_person_count_camera():
                if not person_cam_running[0]:
                    person_cam_running[0] = True
                    threading.Thread(target=run_person_count_camera, daemon=True).start()
                else:
                    person_cam_running[0] = False
            def run_person_count_camera():
                if yolo_person_model is None:
                    msg_text.insert("end", "YOLO模型未正确加载！\n")
                    return
                cap = cv2.VideoCapture(0)
                while person_cam_running[0]:
                    ret, frame = cap.read()
                    if not ret:
                        break
                    results = yolo_person_model.predict(frame)
                    boxes = results[0].boxes
                    person_count = 0
                    for box in boxes:
                        cls = int(box.cls[0])
                        if yolo_person_model.model.names[cls] == 'person':
                            person_count += 1
                            xyxy = box.xyxy[0].cpu().numpy().astype(int)
                            cv2.rectangle(frame, (xyxy[0], xyxy[1]), (xyxy[2], xyxy[3]), (0,255,0), 2)
                            cv2.putText(frame, 'person', (xyxy[0], xyxy[1]-10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0,255,0), 2)
                    cv2.putText(frame, f'Person Count: {person_count}', (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0,0,255), 3)
                    # 转为tkinter可显示图片
                    img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    img = Image.fromarray(img)
                    img = img.resize((220, 180))
                    imgtk = ImageTk.PhotoImage(img)
                    cam_labels[0].imgtk = imgtk
                    cam_labels[0].config(image=imgtk)
                    win.update_idletasks()
                    win.update()
                cap.release()
                cam_labels[0].config(image=None)
            cam_boxes[0].winfo_children()[1].config(command=toggle_person_count_camera)
            # 姿态与手指检测摄像头控制（第二个）
            pose_cam_running = [False]
            def toggle_pose_camera():
                if not pose_cam_running[0]:
                    pose_cam_running[0] = True
                    threading.Thread(target=run_pose_camera, daemon=True).start()
                else:
                    pose_cam_running[0] = False
            def run_pose_camera():
                if yolo_pose_model is None:
                    msg_text.insert("end", "YOLO姿态模型未正确加载！\n")
                    return
                cap = cv2.VideoCapture(0)
                while pose_cam_running[0]:
                    ret, frame = cap.read()
                    if not ret:
                        break
                    results = yolo_pose_model.predict(frame)
                    left_status = "未知"
                    right_status = "未知"
                    for result in results:
                        if hasattr(result, 'keypoints'):
                            kpts = result.keypoints.xy
                            for person in kpts:
                                left_shoulder = person[5]
                                right_shoulder = person[2]
                                left_wrist = person[7]
                                right_wrist = person[4]
                                if left_wrist[1] < left_shoulder[1]:
                                    left_status = "左手腕危险"
                                    frame = draw_chinese_text(frame, "左手腕危险", (int(left_wrist[0]), int(left_wrist[1])-10), color=(0,0,255))
                                else:
                                    left_status = "左手腕安全"
                                    frame = draw_chinese_text(frame, "左手腕安全", (int(left_wrist[0]), int(left_wrist[1])-10), color=(0,255,0))
                                if right_wrist[1] < right_shoulder[1]:
                                    right_status = "右手腕危险"
                                    frame = draw_chinese_text(frame, "右手腕危险", (int(right_wrist[0]), int(right_wrist[1])-10), color=(0,0,255))
                                else:
                                    right_status = "右手腕安全"
                                    frame = draw_chinese_text(frame, "右手腕安全", (int(right_wrist[0]), int(right_wrist[1])-10), color=(0,255,0))
                                # 手指计数（左手）
                                lx, ly = int(left_wrist[0]), int(left_wrist[1])
                                hand_img_l = frame[max(0, ly-60):ly+60, max(0, lx-60):lx+60]
                                if hand_img_l.shape[0] > 0 and hand_img_l.shape[1] > 0:
                                    hand_rgb_l = cv2.cvtColor(hand_img_l, cv2.COLOR_BGR2RGB)
                                    result_hand_l = hands.process(hand_rgb_l)
                                    if result_hand_l.multi_hand_landmarks:
                                        for hand_landmarks in result_hand_l.multi_hand_landmarks:
                                            finger_count_l = count_fingers(hand_landmarks)
                                            frame = draw_chinese_text(frame, f"左手手指:{finger_count_l}", (lx, ly+30), color=(255, 0, 255))
                                            break
                                # 手指计数（右手）
                                rx, ry = int(right_wrist[0]), int(right_wrist[1])
                                hand_img_r = frame[max(0, ry-60):ry+60, max(0, rx-60):rx+60]
                                if hand_img_r.shape[0] > 0 and hand_img_r.shape[1] > 0:
                                    hand_rgb_r = cv2.cvtColor(hand_img_r, cv2.COLOR_BGR2RGB)
                                    result_hand_r = hands.process(hand_rgb_r)
                                    if result_hand_r.multi_hand_landmarks:
                                        for hand_landmarks in result_hand_r.multi_hand_landmarks:
                                            finger_count_r = count_fingers(hand_landmarks)
                                            frame = draw_chinese_text(frame, f"右手手指:{finger_count_r}", (rx, ry+30), color=(0, 255, 255))
                                            break
                    pose_status = f"当前姿态：{left_status}，{right_status}"
                    frame = draw_chinese_text(frame, pose_status, (30, 30), color=(255, 255, 0))
                    img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    img = Image.fromarray(img)
                    img = img.resize((220, 180))
                    imgtk = ImageTk.PhotoImage(img)
                    cam_labels[1].imgtk = imgtk
                    cam_labels[1].config(image=imgtk)
                    win.update_idletasks()
                    win.update()
                cap.release()
                cam_labels[1].config(image=None)
            cam_boxes[1].winfo_children()[1].config(command=toggle_pose_camera)

            # 底部大消息框
            msg_label = tk.Label(win, text="消息框", font=("微软雅黑", 12))
            msg_label.pack(pady=(40, 5))
            msg_text = tk.Text(win, font=("微软雅黑", 12), height=8, width=90)
            msg_text.pack(pady=5)
            # 生成22个手术室名称
            room_names = [f"{room_type}-{i+1}" for room_type in room_types for i in range(2)]
            # 大标题下方添加手术室选择
            select_frame = tk.Frame(win)
            select_frame.pack(pady=(0, 10))
            selected_room = tk.StringVar(value=room_names[0])
            room_cb = ttk.Combobox(select_frame, textvariable=selected_room, values=room_names, font=("微软雅黑", 12), state="readonly", width=28)
            room_cb.pack(side=tk.LEFT, padx=5)
            room_label = tk.Label(select_frame, text=f"当前手术室：{room_names[0]}", font=("微软雅黑", 13, "bold"))
            room_label.pack(side=tk.LEFT, padx=10)
            def on_room_change(event=None):
                room_label.config(text=f"当前手术室：{selected_room.get()}")
            room_cb.bind("<<ComboboxSelected>>", on_room_change)
        frame.bind("<Button-1>", open_monitor_window)
        label.bind("<Button-1>", open_monitor_window)
    # 智能快速HIV筛查系统弹窗绑定
    if module == "智能病理筛查系统":
        def open_hiv_window(event=None):
            win = tk.Toplevel(root)
            win.title("病理快速筛查系统")
            win.geometry("950x650")

            # 从手术信息数据库获取病人姓名
            cursor.execute("SELECT DISTINCT name FROM surgery_info")
            patient_names = [row[0] for row in cursor.fetchall() if row[0]]

            # 流程说明
            process_label = tk.Label(win, text="检测流程：填写信息→加载组织样本→镜检检测→录入结果", font=("微软雅黑", 13, "bold"), anchor="w")
            process_label.pack(pady=(15, 5), anchor="w", padx=20)

            # 信息录入与操作按钮区
            info_frame = tk.Frame(win)
            info_frame.pack(pady=10, padx=20, anchor="w")

            # -- 信息录入 --
            tk.Label(info_frame, text="姓名", font=("微软雅黑", 12)).grid(row=0, column=0, padx=5, pady=5)
            name_var = tk.StringVar()
            name_entry = ttk.Combobox(info_frame, textvariable=name_var, values=patient_names, font=("微软雅黑", 12), width=10)
            name_entry.grid(row=0, column=1, padx=5, pady=5)
            tk.Label(info_frame, text="性别", font=("微软雅黑", 12)).grid(row=0, column=2, padx=5, pady=5)
            gender_var = tk.StringVar()
            gender_cb = ttk.Combobox(info_frame, textvariable=gender_var, values=["男", "女"], font=("微软雅黑", 12), state="readonly", width=5)
            gender_cb.grid(row=0, column=3, padx=5, pady=5)
            gender_cb.current(0)
            tk.Label(info_frame, text="年龄", font=("微软雅黑", 12)).grid(row=0, column=4, padx=5, pady=5)
            age_entry = tk.Entry(info_frame, font=("微软雅黑", 12), width=5)
            age_entry.grid(row=0, column=5, padx=5, pady=5)

            tk.Label(info_frame, text="联系方式", font=("微软雅黑", 12)).grid(row=1, column=0, padx=5, pady=5)
            contact_entry = tk.Entry(info_frame, font=("微软雅黑", 12), width=16)
            contact_entry.grid(row=1, column=1, columnspan=2, padx=5, pady=5)
            tk.Label(info_frame, text="检测结果", font=("微软雅黑", 12)).grid(row=1, column=2, padx=5, pady=5)
            result_var = tk.StringVar()
            result_cb = ttk.Combobox(info_frame, textvariable=result_var, values=["阴性", "阳性"], font=("微软雅黑", 12), state="readonly", width=8)
            result_cb.grid(row=1, column=3, columnspan=2, padx=5, pady=5)
            result_cb.current(0)

            # -- 录入/删除按钮，垂直排列在右侧 --
            btn_side_frame = tk.Frame(info_frame)
            btn_side_frame.grid(row=0, column=6, rowspan=2, padx=(20, 5), sticky="ns")

            tk.Button(btn_side_frame, text="录入", width=10, font=("微软雅黑", 12), command=lambda: add_record()).pack(side=tk.TOP, pady=6)
            tk.Button(btn_side_frame, text="删除", width=10, font=("微软雅黑", 12), command=lambda: delete_record()).pack(side=tk.TOP, pady=6)

            # 血液样本与分割结果区
            img_frame = tk.Frame(win)
            img_frame.pack(pady=8)
            for col, title in enumerate(["原始组织样本", "分割检测结果"]):
                cell = tk.Frame(img_frame, bg="#eaf4fb", width=220, height=220, bd=2, relief="groove")
                cell.grid(row=0, column=col, padx=18, pady=6)
                cell.grid_propagate(False)
                tk.Label(cell, text=title, font=("微软雅黑", 12), bg="#eaf4fb").pack(pady=(8,2))
                if col == 0:
                    sample_panel = tk.Label(cell, bg="#eaf4fb")
                    sample_panel.pack(expand=True)
                else:
                    result_panel = tk.Label(cell, bg="#eaf4fb")
                    result_panel.pack(expand=True)

            def load_sample():
                from tkinter import filedialog
                from PIL import Image, ImageTk
                file_path = filedialog.askopenfilename(filetypes=[("Image Files", "*.png;*.jpg;*.jpeg;*.bmp")])
                if file_path:
                    img = Image.open(file_path).resize((200, 200))
                    img_tk = ImageTk.PhotoImage(img)
                    sample_panel.config(image=img_tk)
                    sample_panel.image = img_tk
                    sample_panel.orig_img = img  # 保存原图

            def segment_sample():
                from PIL import ImageOps
                import numpy as np
                if hasattr(sample_panel, 'orig_img'):
                    img = sample_panel.orig_img.convert('L')  # 转灰度
                    arr = np.array(img)
                    seg = (arr > 128) * 255  # 简单阈值分割
                    seg_img = Image.fromarray(seg.astype(np.uint8))
                    seg_img = ImageOps.colorize(seg_img, black="black", white="red")  # 分割区域着色
                    seg_img = seg_img.resize((200, 200))
                    from PIL import ImageTk
                    seg_tk = ImageTk.PhotoImage(seg_img)
                    result_panel.config(image=seg_tk)
                    result_panel.image = seg_tk
                else:
                    messagebox.showwarning("提示", "请先加载血液样本图片！")

            btn_img_frame = tk.Frame(win)
            btn_img_frame.pack(pady=4)
            tk.Button(btn_img_frame, text="加载组织样本图片", font=("微软雅黑", 12), command=load_sample).pack(side=tk.LEFT, padx=16)
            tk.Button(btn_img_frame, text="镜检检测（分割）", font=("微软雅黑", 12), command=segment_sample).pack(side=tk.LEFT, padx=16)

            # 历史记录列表
            listbox = tk.Listbox(win, font=("微软雅黑", 12), width=100, height=8)
            listbox.pack(pady=15)

            DB_NAME = 'surgery_info.db'

            def init_db():
                with sqlite3.connect(DB_NAME) as db_conn:
                    db_cursor = db_conn.cursor()
                    # 为确保开发过程中表结构最新，先删除旧表再创建
                    db_cursor.execute("DROP TABLE IF EXISTS hiv_test")
                    db_cursor.execute('''
                        CREATE TABLE hiv_test (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            name TEXT,
                            gender TEXT,
                            age INTEGER,
                            contact TEXT,
                            result TEXT,
                            test_time TEXT
                        )
                    ''')

            # 功能函数
            def refresh_list():
                listbox.delete(0, tk.END)
                cursor.execute("SELECT * FROM hiv_test ORDER BY test_time DESC")
                for row in cursor.fetchall():
                    listbox.insert(tk.END, f"ID:{row[0]} | 姓名:{row[1]} | 性别:{row[2]} | 年龄:{row[3]} | 联系方式:{row[4]} | 结果:{row[5]} | 时间:{row[6]}")

            def add_record():
                name = name_entry.get().strip()
                gender = gender_var.get()
                age = age_entry.get().strip()
                contact = contact_entry.get().strip()
                result = result_var.get()
                if name and age.isdigit():
                    test_time = time.strftime("%Y-%m-%d %H:%M:%S")
                    try:
                        with sqlite3.connect(DB_NAME) as db_conn:
                            db_cursor = db_conn.cursor()
                            db_cursor.execute("INSERT INTO hiv_test (name, gender, age, contact, result, test_time) VALUES (?, ?, ?, ?, ?, ?)", (name, gender, int(age), contact, result, test_time))
                        refresh_list()
                    except Exception as e:
                        messagebox.showerror("数据库错误", f"添加记录失败: {e}")
                else:
                    messagebox.showwarning("输入有误", "请填写完整且正确的信息！")

            def delete_record():
                sel = listbox.curselection()
                if not sel:
                    messagebox.showwarning("提示", "请先在列表中选择要删除的记录。")
                    return
                if sel:
                    item = listbox.get(sel[0])
                    id_ = int(item.split('|')[0].replace('ID:', '').strip())
                    try:
                        with sqlite3.connect(DB_NAME) as db_conn:
                            db_cursor = db_conn.cursor()
                            db_cursor.execute("DELETE FROM hiv_test WHERE id=?", (id_,))
                        refresh_list()
                    except Exception as e:
                        messagebox.showerror("数据库错误", f"删除记录失败: {e}")

            def view_records():
                refresh_list()

            def export_records():
                import csv
                from tkinter import filedialog
                file_path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV files', '*.csv')])
                if file_path:
                    with open(file_path, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.writer(f)
                        writer.writerow(['ID', '姓名', '性别', '年龄', '联系方式', '结果', '时间'])
                        cursor.execute("SELECT * FROM hiv_test ORDER BY test_time DESC")
                        for row in cursor.fetchall():
                            writer.writerow(row)
            
            refresh_list()

        frame.bind("<Button-1>", open_hiv_window)
        label.bind("<Button-1>", open_hiv_window)
    # 术中导航系统弹窗绑定
    if module == "多模态术中导航系统":
        def open_navigation_window(event=None):
            win = tk.Toplevel(root)
            win.title("多模态术中导航系统")
            win.geometry("1100x650")
            # 查询手术信息数据库，获取患者姓名、手术类型、主刀医生
            cursor.execute("SELECT id, name, surgery_type, doctor FROM surgery_info")
            surgery_rows = cursor.fetchall()
            patient_names = [row[1] for row in surgery_rows]
            # 左侧信息区
            info_frame = tk.Frame(win, bg="#f6faff", bd=2, relief="ridge")
            info_frame.pack(side=tk.LEFT, fill="y", padx=10, pady=10)
            tk.Label(info_frame, text="手术信息", font=("微软雅黑", 13, "bold"), bg="#f6faff").pack(pady=(10, 8))
            # 患者姓名下拉
            tk.Label(info_frame, text="患者姓名：", font=("微软雅黑", 12), bg="#f6faff").pack(anchor="w", padx=10, pady=(4,0))
            patient_var = tk.StringVar()
            patient_cb = ttk.Combobox(info_frame, textvariable=patient_var, values=patient_names, font=("微软雅黑", 12), state="readonly", width=16)
            patient_cb.pack(anchor="w", padx=10, pady=2)
            # 手术类型下拉
            tk.Label(info_frame, text="手术类型：", font=("微软雅黑", 12), bg="#f6faff").pack(anchor="w", padx=10, pady=(8,0))
            surgery_type_var = tk.StringVar()
            surgery_type_cb = ttk.Combobox(info_frame, textvariable=surgery_type_var, values=[], font=("微软雅黑", 12), state="readonly", width=16)
            surgery_type_cb.pack(anchor="w", padx=10, pady=2)
            # 主刀医生显示
            tk.Label(info_frame, text="主刀医生：", font=("微软雅黑", 12), bg="#f6faff").pack(anchor="w", padx=10, pady=(8,0))
            doctor_var = tk.StringVar()
            doctor_label = tk.Label(info_frame, textvariable=doctor_var, font=("微软雅黑", 12), bg="#f6faff")
            doctor_label.pack(anchor="w", padx=10, pady=2)
            # 选择患者后自动填充手术类型和主刀医生
            def on_patient_select(event=None):
                sel = patient_var.get()
                for row in surgery_rows:
                    if row[1] == sel:
                        surgery_type_var.set(row[2])
                        surgery_type_cb['values'] = [row[2]]
                        doctor_var.set(row[3])
                        break
            patient_cb.bind("<<ComboboxSelected>>", on_patient_select)
            # 默认选中第一个患者
            if patient_names:
                patient_var.set(patient_names[0])
                on_patient_select()
            # 手术室下拉
            tk.Label(info_frame, text="手术室：", font=("微软雅黑", 12), bg="#f6faff").pack(anchor="w", padx=10, pady=(8,0))
            room_names = [f"{room_type}-{i+1}" for room_type in room_types for i in range(2)]
            room_var = tk.StringVar()
            room_cb = ttk.Combobox(info_frame, textvariable=room_var, values=room_names, font=("微软雅黑", 12), state="readonly", width=16)
            room_cb.pack(anchor="w", padx=10, pady=2)
            if room_names:
                room_var.set(room_names[0])

            # 配准结果区分为左右两个大框
            main_frame = tk.Frame(win, bg="#eaf4fb")
            main_frame.pack(fill="both", expand=True, padx=10, pady=10)
            # 左侧的框
            left_cell = tk.Frame(main_frame, bg="#f6faff", bd=2, relief="ridge", width=480, height=500)
            left_cell.pack(side=tk.LEFT, fill="both", expand=True, padx=(0,10))
            left_cell.pack_propagate(False)
         
            # 4x2影像区块
            block_names = ["横断位", "矢状面", "冠状面", "原始影像", "T1", "FLAIR", "T1CE", "T2"]
            block_panels = {}
            block_images = {}
            for idx, name in enumerate(block_names):
                row, col = divmod(idx, 2)
                cell = tk.Frame(left_cell, bg="#eaf4fb", width=180, height=90, bd=2, relief="groove")
                cell.grid(row=row, column=col, padx=8, pady=12, sticky="nsew")
                cell.pack_propagate(False)
                tk.Label(cell, text=name, font=("微软雅黑", 11), bg="#eaf4fb").pack()
                img_panel = tk.Label(cell, bg="#eaf4fb")
                img_panel.pack(expand=True)
                block_panels[name] = img_panel
                block_images[name] = None
                def make_import_func(name=name, cell=cell):
                    def import_img():
                        from tkinter import filedialog
                        from PIL import Image, ImageTk
                        if name in ["T1", "FLAIR", "T1CE", "T2"]:
                            # 1. 选择面
                            plane = tkinter.simpledialog.askstring(
                                "选择切面", "请输入切面类型: 横断面(Axial)、矢状面(Sagittal)、冠状面(Coronal)",
                                initialvalue="横断面"
                            )
                            if not plane or plane not in ["横断面", "矢状面", "冠状面"]:
                                tk.messagebox.showwarning("提示", "请选择有效的切面类型！")
                                return
                            # 2. 选择3D影像文件
                            file_path = filedialog.askopenfilename(filetypes=[("NIfTI Files", "*.nii;*.nii.gz")])
                            if not file_path:
                                return
                            # 3. 读取3D影像并截取中间层
                            img_nii = nib.load(file_path)
                            data = img_nii.get_fdata()
                            if plane == "横断面":
                                slice_img = data[:, :, data.shape[2]//2]
                            elif plane == "矢状面":
                                slice_img = data[data.shape[0]//2, :, :]
                            elif plane == "冠状面":
                                slice_img = data[:, data.shape[1]//2, :]
                            # 4. 归一化并转为uint8
                            slice_img = np.rot90(slice_img)
                            slice_img = (slice_img - np.min(slice_img)) / (np.ptp(slice_img) + 1e-8) * 255
                            slice_img = slice_img.astype(np.uint8)
                            img = Image.fromarray(slice_img)
                            w = cell.winfo_width() or 160
                            h = cell.winfo_height() or 70
                            img = img.resize((w-20, h-30))
                            img_tk = ImageTk.PhotoImage(img)
                            block_panels[name].config(image=img_tk)
                            block_panels[name].image = img_tk
                            block_images[name] = img
                        else:
                            file_path = filedialog.askopenfilename(filetypes=[("Image Files", "*.png;*.jpg;*.jpeg;*.bmp")])
                            if file_path:
                                w = cell.winfo_width() or 160
                                h = cell.winfo_height() or 70
                                img = Image.open(file_path).resize((w-20, h-30))
                                img_tk = ImageTk.PhotoImage(img)
                                block_panels[name].config(image=img_tk)
                                block_panels[name].image = img_tk
                                block_images[name] = img
                    return import_img
                btn = tk.Button(
                    cell, text=f"导入{name}", font=("微软雅黑", 11, "bold"),
                    command=make_import_func(), bg="#43a047", fg="white",
                    relief="groove", width=12, activebackground="#388e3c", activeforeground="white", bd=0, cursor="hand2"
                )
                btn.pack(pady=(2,10))
                btn.bind("<Enter>", lambda e, b=btn: b.config(bg="#388e3c"))
                btn.bind("<Leave>", lambda e, b=btn: b.config(bg="#43a047"))
            # 让每行每列都能自适应拉伸
            for i in range(4):
                left_cell.rowconfigure(i, weight=1)
            for j in range(2):
                left_cell.columnconfigure(j, weight=1)
            # 右侧：配准结果区
            right_cell = tk.Frame(main_frame, bg="#eaf4fb", bd=2, relief="ridge", width=480, height=340)
            right_cell.pack(side=tk.LEFT, fill="both", expand=True)
            right_cell.pack_propagate(False)
            tk.Label(right_cell, text="配准结果", font=("微软雅黑", 15, "bold"), bg="#eaf4fb").pack(pady=(16, 8))
            reg_cell = tk.Frame(right_cell, bg="#eaf4fb", width=440, height=240, bd=2, relief="groove")
            reg_cell.pack(pady=20)
            reg_cell.pack_propagate(False)
            global reg_img_panel
            reg_img_panel = tk.Label(reg_cell, bg="#eaf4fb")
            reg_img_panel.pack(expand=True)
            # 按钮区
            from PIL import Image, ImageTk, ImageDraw
            def register_all():
                from tkinter import filedialog, simpledialog, messagebox, Toplevel, Label
                from PIL import Image, ImageTk
                import nibabel as nib
                import numpy as np
                import skimage.exposure
                import matplotlib.pyplot as plt
                from io import BytesIO

                file_paths = filedialog.askopenfilenames(
                    title="请选择四个模态的NIfTI文件（T1, T2, FLAIR, T1CE）",
                    filetypes=[("NIfTI Files", "*.nii;*.nii.gz")]
                )
                if not file_paths or len(file_paths) != 4:
                    messagebox.showwarning("提示", "请一次性选择四个NIfTI文件（T1, T2, FLAIR, T1CE）！")
                    return

                plane = simpledialog.askstring(
                    "选择切面", "请输入切面类型: 横断面(Axial)、矢状面(Sagittal)、冠状面(Coronal)",
                    initialvalue="横断面"
                )
                if not plane or plane not in ["横断面", "矢状面", "冠状面"]:
                    messagebox.showwarning("提示", "请选择有效的切面类型！")
                    return

                nii_imgs = [nib.load(p) for p in file_paths]
                data_shapes = [img.get_fdata().shape for img in nii_imgs]
                if len(set(data_shapes)) != 1:
                    messagebox.showwarning("提示", "四个模态的shape不一致！")
                    return
                shape = data_shapes[0]
                axis = {"横断面":2, "矢状面":0, "冠状面":1}[plane]
                max_slice = shape[axis]
                slice_idx = simpledialog.askinteger(
                    "选择层数", f"请输入层数（1-{max_slice}）", minvalue=1, maxvalue=max_slice, initialvalue=max_slice//2
                )
                if slice_idx is None:
                    return
                slice_idx -= 1  # 转为0-based

                def load_nii_slice(img, slice_idx, axis):
                    data = img.get_fdata()
                    if axis == 0:
                        arr = data[slice_idx, :, :]
                    elif axis == 1:
                        arr = data[:, slice_idx, :]
                    else:
                        arr = data[:, :, slice_idx]
                    arr = (arr - arr.min()) / (arr.max() - arr.min() + 1e-8)
                    return arr

                mods = ["T1", "T2", "FLAIR", "T1CE"]
                slices = {mod: load_nii_slice(img, slice_idx, axis) for mod, img in zip(mods, nii_imgs)}
                enhanced_slices = {mod: skimage.exposure.equalize_adapthist(arr) for mod, arr in slices.items()}

                # 单模态图片（灰度）
                single_imgs = {}
                for mod in mods:
                    arr = (enhanced_slices[mod] * 255).astype(np.uint8)
                    img = Image.fromarray(arr, mode="L")
                    single_imgs[mod] = img
# 融合图片（matplotlib风格）
                rgb = np.zeros(enhanced_slices['T1'].shape + (4,), dtype=np.float32)
                rgb[..., 0] = enhanced_slices['FLAIR']   # R
                rgb[..., 1] = enhanced_slices['T1']      # G
                rgb[..., 2] = enhanced_slices['T2']      # B
                rgb[..., 3] = enhanced_slices['T1CE']    # Alpha
                rgb = np.clip(rgb, 0, 1)
                fig, ax = plt.subplots(figsize=(4, 4), facecolor='black')
                ax.imshow(rgb)
                ax.axis('off')
                buf = BytesIO()
                plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0)
                plt.close(fig)
                buf.seek(0)
                fusion_img = Image.open(buf)

                # 弹出新窗口展示
                win = Toplevel()
                win.title("多模态融合结果展示")
                win.geometry("1200x350")
                # 2行5列布局
                labels = []
                img_tks = []
                for i, mod in enumerate(mods):
                    img = single_imgs[mod].resize((220, 220))
                    img_tk = ImageTk.PhotoImage(img)
                    lbl = Label(win, image=img_tk, text=mod, compound="top", font=("微软雅黑", 12, "bold"))
                    lbl.grid(row=0, column=i, padx=10, pady=10)
                    labels.append(lbl)
                    img_tks.append(img_tk)
                # 融合图
                fusion_img = fusion_img.resize((220, 220))
                fusion_img_tk = ImageTk.PhotoImage(fusion_img)
                lbl_fusion = Label(win, image=fusion_img_tk, text="融合结果", compound="top", font=("微软雅黑", 12, "bold"))
                lbl_fusion.grid(row=0, column=4, padx=10, pady=10)
                img_tks.append(fusion_img_tk)
                # 防止图片被回收
                win.img_tks = img_tks

            # 新增：在配准结果区（right_cell）内添加按钮，靠右下角
            btn_frame = tk.Frame(right_cell, bg="#eaf4fb")
            btn_frame.pack(side=tk.BOTTOM, anchor="e", pady=(8, 12), padx=(0, 16), fill="x")
            tk.Button(btn_frame, text="多模态配准", font=("微软雅黑", 12), command=register_all, bg="#4a90e2", fg="white", relief="flat", width=18).pack(side=tk.RIGHT)
           
            # 温馨提示框整体右移，放到配准结果区（right_cell）右下角
            tip_frame = tk.Frame(right_cell, bg="#fffde7", bd=2, relief="groove")
            tip_frame.pack(side=tk.BOTTOM, anchor="e", padx=(0,16), pady=(0,12))
            tip_text = (
                "温馨提示：\n"
                "本系统主要针对脑部的核磁共振影像的4种模态：\n"
                "T1加权成像 (T1)\n"
                "流体衰减反转恢复成像 (FLAIR)\n"
                "T1加权钆增强成像 (T1CE)\n"
                "T2加权成像 (T2)的图像配准功能\n。"
            )
            tip_scrollbar = tk.Scrollbar(tip_frame, orient="vertical")
            tip_text_widget = tk.Text(tip_frame, font=("微软雅黑", 11), bg="#fffde7", fg="#d84315", height=7, wrap="word", relief="flat", yscrollcommand=tip_scrollbar.set)
            tip_text_widget.insert("1.0", tip_text)
            tip_text_widget.config(state="disabled")
            tip_text_widget.pack(side="left", fill="both", expand=True, padx=(12,0), pady=10)
            tip_scrollbar.config(command=tip_text_widget.yview)
            tip_scrollbar.pack(side="right", fill="y", pady=10)
        frame.bind("<Button-1>", open_navigation_window)
        label.bind("<Button-1>", open_navigation_window)
    # 蓝心大模型自助问答弹窗绑定
    if module == "蓝心大模型自助问答":
        def open_llm_qa_window(event=None):
            win = tk.Toplevel(root)
            win.title("蓝心大模型自助问答")
            win.geometry("700x600")
            win.configure(bg="#f6faff")
            tk.Label(win, text="特别致谢：感谢vivo公司为我队参加复赛提供大模型权限，在此特别致谢。", font=("微软雅黑", 12, "bold"), fg="#d84315", bg="#fffde7", pady=8, bd=2, relief="groove").pack(pady=(12, 2), fill="x", padx=18)
            tk.Label(win, text="问答助手的基座模型是vivo-BlueLM-TB-Pro，对模型进行微调，欢迎您使用来进行问答。", font=("微软雅黑", 13, "bold"), fg="#1a237e", bg="#f6faff").pack(pady=(6, 2))
            try:
                ad_img1 = Image.open("p1.png").resize((320, 80))
                ad_img2 = Image.open("p2.png").resize((320, 80))
                ad_photo1 = ImageTk.PhotoImage(ad_img1)
                ad_photo2 = ImageTk.PhotoImage(ad_img2)
                ad_frame = tk.Frame(win, bg="#e0e7ef", bd=2, relief="ridge")
                ad_frame.pack(pady=(18, 8))
                ad_label1 = tk.Label(ad_frame, image=ad_photo1, bg="#e0e7ef", bd=1, relief="solid")
                ad_label1.image = ad_photo1
                ad_label1.pack(side=tk.LEFT, padx=12, pady=6)
                ad_label2 = tk.Label(ad_frame, image=ad_photo2, bg="#e0e7ef", bd=1, relief="solid")
                ad_label2.image = ad_photo2
                ad_label2.pack(side=tk.LEFT, padx=12, pady=6)
            except Exception as e:
                tk.Label(win, text="[广告图片加载失败]", font=("微软雅黑", 10), fg="red", bg="#f6faff").pack(pady=10)
            sep = tk.Frame(win, height=2, bg="#d0d7e5", bd=0, relief="flat")
            sep.pack(fill="x", padx=30, pady=(0, 6))
            chat_outer = tk.Frame(win, bg="#f6faff")
            chat_outer.pack(pady=4, fill="both", expand=True)
            chat_canvas = tk.Canvas(chat_outer, bg="#eaf4fb", bd=0, highlightthickness=0)
            chat_canvas.pack(side=tk.LEFT, fill="both", expand=True, padx=(8,0), pady=4)
            chat_scroll = tk.Scrollbar(chat_outer, command=chat_canvas.yview, width=18, troughcolor="#e0e7ef", bg="#4a90e2", activebackground="#1976d2", relief="flat", bd=2)
            chat_scroll.pack(side=tk.RIGHT, fill="y", padx=(0,4), pady=6)
            chat_canvas.configure(yscrollcommand=chat_scroll.set)
            chat_frame = tk.Frame(chat_canvas, bg="#eaf4fb")
            chat_canvas.create_window((0,0), window=chat_frame, anchor="nw")
            def on_frame_configure(event):
                chat_canvas.configure(scrollregion=chat_canvas.bbox("all"))
            chat_frame.bind("<Configure>", on_frame_configure)
            def add_bubble(text, sender="user"):
                bubble_frame = tk.Frame(chat_frame, bg="#eaf4fb")
                if sender == "user":
                    bubble = tk.Label(bubble_frame, text=text, font=("微软雅黑", 12), bg="#4a90e2", fg="white", padx=14, pady=8, wraplength=380, justify="left"
                        , anchor="e", bd=0, relief="solid")
                    bubble.pack(side=tk.RIGHT, anchor="e", padx=(40,8), pady=4)
                else:
                    bubble = tk.Label(bubble_frame, text=text, font=("微软雅黑", 12), bg="#b2dfdb", fg="#1a237e", padx=14, pady=8, wraplength=380, justify="left"
                        , anchor="w", bd=0, relief="solid")
                    bubble.pack(side=tk.LEFT, anchor="w", padx=(8,40), pady=4)
                bubble_frame.pack(fill="x", anchor="w")
                chat_canvas.update_idletasks()
                chat_canvas.yview_moveto(1.0)
            input_frame = tk.Frame(win, bg="#f6faff")
            input_frame.pack(pady=10, fill="x")
            input_entry = tk.Entry(input_frame, font=("微软雅黑", 12), width=60, relief="solid", bd=2, highlightthickness=1, highlightbackground="#b3d1f7", highlightcolor="#4a90e2")
            input_entry.pack(side=tk.LEFT, padx=8, fill="x", expand=True, ipady=4)
            # 新增：多轮对话上下文和session_id
            session_id = str(uuid.uuid4())
            messages = []
            def send_question():
                question = input_entry.get().strip()
                if question:
                    add_bubble(f"你：{question}", sender="user")
                    messages.append({"role": "user", "content": question})
                    input_entry.delete(0, tk.END)
                    # 显示思考中气泡
                    add_bubble("蓝心大模型：思考中...", sender="ai")
                    win.update()
                    # 联网请求AI
                    answer = blue_llm_ask(messages, session_id)
                    add_bubble(f"蓝心大模型：{answer}", sender="ai")
                    messages.append({"role": "assistant", "content": answer})
            send_btn = tk.Button(input_frame, text="发送", font=("微软雅黑", 12, "bold"), width=10, bg="#4a90e2", fg="white", activebackground="#357abd", activeforeground="white", relief="flat", cursor="hand2", bd=0)
            send_btn.config(command=send_question)
            send_btn.pack(side=tk.LEFT, padx=8, ipadx=4, ipady=2)
            def on_enter(e):
                send_btn.config(bg="#357abd")
            def on_leave(e):
                send_btn.config(bg="#4a90e2")
            send_btn.bind("<Enter>", on_enter)
            send_btn.bind("<Leave>", on_leave)
            input_entry.bind('<Return>', lambda e: send_question())
        frame.bind("<Button-1>", open_llm_qa_window)
        label.bind("<Button-1>", open_llm_qa_window)
    # 多模态术前影像分析弹窗绑定
    if module == "多模态术前影像分析":
        def open_multimodal_analysis_window(event=None):
            win = tk.Toplevel(root)
            win.title("多模态术前影像分析")
            win.geometry("1100x700")
            win.configure(bg="#f6faff")
            from tkinter import ttk
            from PIL import Image, ImageTk
            # 六种模态，增加胃肠镜
            modalities = ['DR', 'CT', 'MRI', 'PET-CT', '超声', '胃肠镜']
            images_dict = {mod: [] for mod in modalities}  # {模态: [(path, PIL.Image, ImageTk.PhotoImage)]}
            current_idx = {mod: 0 for mod in modalities}
            # 左侧缩略图区（按模态分组）
            left_frame = tk.Frame(win, bg="#f6faff", bd=2, relief="ridge")
            left_frame.pack(side=tk.LEFT, fill="y", padx=10, pady=10)
            tk.Label(left_frame, text="影像缩略图", font=("微软雅黑", 13, "bold"), bg="#f6faff").pack(pady=(10, 8))
            thumb_notebook = ttk.Notebook(left_frame)
            thumb_frames = {}
            for mod in modalities:
                tab = tk.Frame(thumb_notebook, bg="#f6faff")
                # 滚动条和canvas并排，滚动条始终可见
                thumb_canvas = tk.Canvas(tab, width=120, height=500, bg="#f6faff", bd=0, highlightthickness=0)
                thumb_canvas.pack(side=tk.LEFT, fill="y", expand=True)
                thumb_scroll = tk.Scrollbar(tab, orient="vertical", command=thumb_canvas.yview)
                thumb_scroll.pack(side=tk.RIGHT, fill="y")
                thumb_canvas.config(yscrollcommand=thumb_scroll.set)
                thumb_frame = tk.Frame(thumb_canvas, bg="#f6faff")
                thumb_canvas.create_window((0,0), window=thumb_frame, anchor="nw")
                def make_thumb_configure(canvas=thumb_canvas):
                    return lambda event: canvas.configure(scrollregion=canvas.bbox("all"))
                thumb_frame.bind("<Configure>", make_thumb_configure(thumb_canvas))
                thumb_frames[mod] = (thumb_frame, thumb_canvas)
                thumb_notebook.add(tab, text=mod)
            thumb_notebook.pack(fill="y", expand=True)
            # 右侧主影像显示区（2*3网格，最后一行为后处理结果）
            right_frame = tk.Frame(win, bg="#eaf4fb", bd=2, relief="ridge")
            right_frame.pack(side=tk.RIGHT, fill="both", expand=True, padx=10, pady=10)
            tk.Label(right_frame, text="主影像显示区", font=("微软雅黑", 12, "bold"), bg="#eaf4fb").pack(pady=(10, 2))
            grid_frame = tk.Frame(right_frame, bg="#eaf4fb")
            grid_frame.pack(pady=10, padx=10, fill="both", expand=True)
            img_labels = {}
            label_names = modalities
            for i in range(2):
                for j in range(3):
                    idx = i*3 + j
                    if idx >= 6:
                        continue
                    img_panel = tk.Label(grid_frame, bg="#eaf4fb")
                    img_panel.grid(row=2*i, column=j, padx=12, pady=(12,0), sticky="n")
                    name = label_names[idx]
                    tk.Label(grid_frame, text=name, font=("微软雅黑", 11, "bold"), bg="#eaf4fb").grid(row=2*i+1, column=j, pady=(0,12), sticky="n")
                    img_labels[name] = img_panel
            for i in range(4):
                grid_frame.rowconfigure(i, weight=1)
            for j in range(3):
                grid_frame.columnconfigure(j, weight=1)
            # 后处理结果区单独一行
            postprocess_label = tk.Label(right_frame, text="后处理结果", font=("微软雅黑", 11, "bold"), bg="#eaf4fb")
            postprocess_label.pack(pady=(0,2))
            postprocess_img_panel = tk.Label(right_frame, bg="#eaf4fb")
            postprocess_img_panel.pack(pady=(0,10))
            img_labels["后处理结果"] = postprocess_img_panel
            # 操作按钮区
            btn_frame = tk.Frame(right_frame, bg="#eaf4fb")
            btn_frame.pack(pady=10)
            def import_images(mod):
                from tkinter import filedialog
                file_paths = filedialog.askopenfilenames(filetypes=[("Image Files", "*.png;*.jpg;*.jpeg;*.bmp")])
                for path in file_paths:
                    img = Image.open(path)
                    thumb = img.copy().resize((100, 80))
                    thumb_tk = ImageTk.PhotoImage(thumb)
                    images_dict[mod].append((path, img, thumb_tk))
                refresh_thumbnails(mod)
                if images_dict[mod]:
                    show_main_image(mod, 0)
            def show_main_image(mod, idx):
                if 0 <= idx < len(images_dict[mod]):
                    img = images_dict[mod][idx][1].copy().resize((200, 150))  # 缩小图片
                    img_tk = ImageTk.PhotoImage(img)
                    img_labels[mod].config(image=img_tk)
                    img_labels[mod].image = img_tk
                    current_idx[mod] = idx
            def refresh_thumbnails(mod):
                thumb_frame, thumb_canvas = thumb_frames[mod]
                for widget in thumb_frame.winfo_children():
                    widget.destroy()
                for i, (path, img, thumb_tk) in enumerate(images_dict[mod]):
                    btn = tk.Button(thumb_frame, image=thumb_tk, command=lambda idx=i, m=mod: show_main_image(m, idx), bd=2, relief="groove")
                    btn.pack(pady=6)
                thumb_canvas.update_idletasks()
                thumb_canvas.yview_moveto(1.0)
                thumb_canvas.configure(scrollregion=thumb_canvas.bbox("all"))
            for mod in modalities:
                tk.Button(btn_frame, text=f"导入{mod}影像", font=("微软雅黑", 12), command=lambda m=mod: import_images(m), bg="#4a90e2", fg="white", relief="flat").pack(side=tk.LEFT, padx=8)
            # 后处理按钮区
            post_frame = tk.Frame(right_frame, bg="#eaf4fb")
            post_frame.pack(pady=8)
            def enhance_image():
                pass  # 预留图像增强回调
            def register_image():
                pass  # 预留图像配准回调
            def detect_object():
                # 弹出模态选择窗口
                modal_win = tk.Toplevel(win)
                modal_win.title("选择影像模态")
                modal_win.geometry("320x140")
                modal_win.grab_set()  # 模态
                tk.Label(modal_win, text="请选择要检测的影像模态：", font=("微软雅黑", 12)).pack(pady=(18, 8))
                modalities_to_choose = ['DR', 'CT', 'MRI', '胃肠镜', '超声']
                sel_var = tk.StringVar(value=modalities_to_choose[0])
                sel_cb = ttk.Combobox(modal_win, textvariable=sel_var, values=modalities_to_choose, font=("微软雅黑", 12), state="readonly", width=12)
                sel_cb.pack(pady=4)
                def on_ok():
                    sel = sel_var.get()
                    if not images_dict[sel]:
                        messagebox.showwarning("提示", f"请先导入{sel}影像！")
                        modal_win.destroy()
                        return
                    if sel == 'MRI':
                        if yolo_model is None:
                            messagebox.showerror("错误", "YOLO模型未正确加载！")
                            modal_win.destroy()
                            return
                        # 获取当前MRI主影像路径
                        img_path = images_dict['MRI'][current_idx['MRI']][0]
                        # 推理
                        results = yolo_model.predict(img_path)
                        # 获取推理结果图片
                        result_img = results[0].plot()
                        # 转为PIL Image
                        pil_img = Image.fromarray(result_img)
                        # 显示到后处理结果区
                        pil_img = pil_img.resize((220, 180))
                        img_tk = ImageTk.PhotoImage(pil_img)
                        postprocess_img_panel.config(image=img_tk)
                        postprocess_img_panel.image = img_tk
                        modal_win.destroy()
                        return
                    # 其他模态可自定义其他检测逻辑
                    messagebox.showinfo("提示", f"暂未实现{sel}的目标检测功能。")
                    modal_win.destroy()
                tk.Button(modal_win, text="确定", font=("微软雅黑", 11), command=on_ok, bg="#4a90e2", fg="white").pack(pady=12)
            def segment_image():
                pass  # 预留语义分割回调
            def attribute_recognition():
                pass  # 预留属性识别检测回调
            def clear_postprocess():
                img_labels["后处理结果"].config(image=None)
                img_labels["后处理结果"].image = None
            def signal_ml():
                pass  # 预留信号处理/机器学习回调
            tk.Button(post_frame, text="图像增强", font=("微软雅黑", 12), command=enhance_image, bg="#43a047", fg="white", relief="flat").pack(side=tk.LEFT, padx=8)
            tk.Button(post_frame, text="图像配准", font=("微软雅黑", 12), command=register_image, bg="#1976d2", fg="white", relief="flat").pack(side=tk.LEFT, padx=8)
            tk.Button(post_frame, text="单阶段目标检测", font=("微软雅黑", 12), command=detect_object, bg="#ff9800", fg="white", relief="flat").pack(side=tk.LEFT, padx=8)
            tk.Button(post_frame, text="属性识别检测", font=("微软雅黑", 12), command=attribute_recognition, bg="#009688", fg="white", relief="flat").pack(side=tk.LEFT, padx=8)
            tk.Button(post_frame, text="语义分割", font=("微软雅黑", 12), command=segment_image, bg="#8e24aa", fg="white", relief="flat").pack(side=tk.LEFT, padx=8)
            tk.Button(post_frame, text="清空后处理结果", font=("微软雅黑", 12), command=clear_postprocess, bg="#bdbdbd", fg="black", relief="flat").pack(side=tk.LEFT, padx=8)
            
        frame.bind("<Button-1>", open_multimodal_analysis_window)
        label.bind("<Button-1>", open_multimodal_analysis_window)
    # 多模态术后生命体征监管弹窗绑定
    if module == "多模态术后生命体征监管":
        def open_vitals_monitor_window(event=None):
            import random
            import matplotlib
            matplotlib.use('TkAgg')
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            from matplotlib.figure import Figure
            win = tk.Toplevel(root)
            win.title("生命体征监控")
            win.geometry("1200x750")
            win.configure(bg="#f6faff")
            # ====== 顶部手术信息区 ======
            cursor.execute("SELECT id, name, surgery_type, doctor FROM surgery_info")
            surgery_rows = cursor.fetchall()
            patient_names = [row[1] for row in surgery_rows]
            info_frame = tk.Frame(win, bg="#f6faff")
            info_frame.pack(pady=(12, 2), fill="x")
            tk.Label(info_frame, text="患者：", font=("微软雅黑", 12), bg="#f6faff").grid(row=0, column=0, padx=6)
            patient_var = tk.StringVar()
            patient_cb = ttk.Combobox(info_frame, textvariable=patient_var, values=patient_names, font=("微软雅黑", 12), state="readonly", width=12)
            patient_cb.grid(row=0, column=1, padx=6)
            tk.Label(info_frame, text="手术类型：", font=("微软雅黑", 12), bg="#f6faff").grid(row=0, column=2, padx=6)
            surgery_type_var = tk.StringVar()
            tk.Label(info_frame, textvariable=surgery_type_var, font=("微软雅黑", 12), bg="#f6faff").grid(row=0, column=3, padx=6)
            tk.Label(info_frame, text="主刀医生：", font=("微软雅黑", 12), bg="#f6faff").grid(row=0, column=4, padx=6)
            doctor_var = tk.StringVar()
            tk.Label(info_frame, textvariable=doctor_var, font=("微软雅黑", 12), bg="#f6faff").grid(row=0, column=5, padx=6)
            tk.Label(info_frame, text="手术室：", font=("微软雅黑", 12), bg="#f6faff").grid(row=0, column=6, padx=6)
            room_types = [
                "普通外科手术室", "心脏外科手术室", "神经外科手术室", "骨科手术室", "妇产科手术室",
                "眼科手术室", "耳鼻喉科手术室", "急诊手术室", "日间手术室", "介入放射学手术室", "混合手术室"
            ]
            room_names = [f"{room_type}-{i+1}" for room_type in room_types for i in range(2)]
            room_var = tk.StringVar()
            room_cb = ttk.Combobox(info_frame, textvariable=room_var, values=room_names, font=("微软雅黑", 12), state="readonly", width=18)
            room_cb.grid(row=0, column=7, padx=6)
            # ====== 温馨提示框 ======
            tip_frame = tk.Frame(win, bg="#fffde7", bd=2, relief="groove")
            tip_frame.pack(pady=(6, 12), padx=18, fill="x")
            tip_text = (
                "温馨提示：\n"
                "1. 本模块用于实时监控患者的心率、血压、血氧等生命体征。\n"
                "2. 本队伍在该系统上集成可穿戴设备和嵌入式检测设备的api接口\n"
                "3. 若发现异常波动，请及时通知医护人员。\n"
                "4. 监控数据仅供参考，最终诊断以医生意见为准。"
            )
            tip_scrollbar = tk.Scrollbar(tip_frame, orient="vertical")
            tip_text_widget = tk.Text(tip_frame, font=("微软雅黑", 11), bg="#fffde7", fg="#d84315", height=5, wrap="word", relief="flat", yscrollcommand=tip_scrollbar.set)
            tip_text_widget.insert("1.0", tip_text)
            tip_text_widget.config(state="disabled")
            tip_text_widget.pack(side="left", fill="both", expand=True, padx=(12,0), pady=8)
            tip_scrollbar.config(command=tip_text_widget.yview)
            tip_scrollbar.pack(side="right", fill="y", pady=8)
            # 联动患者信息
            def on_patient_select(event=None):
                sel = patient_var.get()
                for row in surgery_rows:
                    if row[1] == sel:
                        surgery_type_var.set(row[2])
                        doctor_var.set(row[3])
                        break
            patient_cb.bind("<<ComboboxSelected>>", on_patient_select)
            if patient_names:
                patient_var.set(patient_names[0])
                on_patient_select()
            if room_names:
                room_var.set(room_names[0])
            # ====== 中部监控区 ======
            mid_frame = tk.Frame(win, bg="#f6faff")
            mid_frame.pack(pady=8, fill="both", expand=True)
            # 体征卡片
            vitals = {
                '心率': [random.randint(60, 100)],
                '血压': [f"{random.randint(110, 130)}/{random.randint(70, 85)}"],
                '血氧': [random.randint(95, 100)],
                '呼吸频率': [random.randint(12, 20)],
                '体温': [round(random.uniform(36.0, 37.5), 1)]
            }
            card_frame = tk.Frame(mid_frame, bg="#f6faff")
            card_frame.grid(row=0, column=0, columnspan=4, pady=8)
            card_labels = {}
            for i, (k, v) in enumerate(vitals.items()):
                card = tk.Frame(card_frame, bg="#eaf4fb", bd=2, relief="ridge")
                card.grid(row=0, column=i, padx=18)
                val = tk.Label(card, text=str(v[0]), font=("微软雅黑", 22, "bold"), fg="#1976d2", bg="#eaf4fb")
                val.pack(pady=(10,2))
                tk.Label(card, text=k, font=("微软雅黑", 13), bg="#eaf4fb").pack(pady=(0,10))
                card_labels[k] = val
            # 四区：心率曲线、心电图、脑电图
            # 1. Heart Rate History
            fig1 = Figure(figsize=(3.5,2.2), dpi=100)
            ax1 = fig1.add_subplot(111)
            ax1.set_title("Heart Rate History")
            ax1.set_xlabel("Time")
            ax1.set_ylabel("Heart Rate (bpm)")
            line1, = ax1.plot(list(range(len(vitals['心率']))), vitals['心率'], color="#1976d2", marker='o')
            canvas1 = FigureCanvasTkAgg(fig1, master=mid_frame)
            canvas1.get_tk_widget().grid(row=1, column=0, padx=10, pady=10)
            # 2. ECG
            fig2 = Figure(figsize=(3.5,2.2), dpi=100)
            ax2 = fig2.add_subplot(111)
            ax2.set_title("ECG")
            ax2.set_xlabel("Time (ms)")
            ax2.set_ylabel("Voltage (mV)")
            t_ecg = np.linspace(0, 1, 300)
            def synthetic_ecg(length=300):
                t = np.linspace(0, 1, length)
                # P wave
                p = 0.1 * np.sin(2 * np.pi * 5 * t)
                # QRS complex
                qrs = -0.5 * np.exp(-((t-0.3)/0.03)**2)
                qrs += 1.2 * np.exp(-((t-0.32)/0.01)**2)
                qrs += -0.7 * np.exp(-((t-0.34)/0.01)**2)
                # T wave
                t_wave = 0.2 * np.sin(2 * np.pi * 1.5 * (t-0.5))
                ecg = p + qrs + t_wave
                return ecg
            ecg_wave = synthetic_ecg()
            line2, = ax2.plot(t_ecg, ecg_wave, color="#e53935")
            canvas2 = FigureCanvasTkAgg(fig2, master=mid_frame)
            canvas2.get_tk_widget().grid(row=1, column=1, padx=10, pady=10)
            # 3. EEG
            fig3 = Figure(figsize=(3.5,2.2), dpi=100)
            ax3 = fig3.add_subplot(111)
            ax3.set_title("EEG")
            ax3.set_xlabel("Time (ms)")
            ax3.set_ylabel("Voltage (mV)")
            t_eeg = [i for i in range(300)]
            eeg_wave = 20*np.sin(2*np.pi*np.array(t_eeg)/40) + 10*np.sin(2*np.pi*np.array(t_eeg)/10) + 5*np.random.randn(300)
            line3, = ax3.plot(t_eeg, eeg_wave, color="#3949ab")
            canvas3 = FigureCanvasTkAgg(fig3, master=mid_frame)
            canvas3.get_tk_widget().grid(row=1, column=2, padx=10, pady=10)
            # ECG动态波形缓冲区
            ecg_buffer = list(synthetic_ecg(300))
            def update_ecg():
                # 新增一个点，移除最左侧点
                t = np.linspace(0, 1, 300)
                # 生成新点（用合成心电周期+噪声）
                new_point = 0.1 * np.sin(2 * np.pi * 5 * t[-1])
                new_point += -0.5 * np.exp(-((t[-1]-0.3)/0.03)**2)
                new_point += 1.2 * np.exp(-((t[-1]-0.32)/0.01)**2)
                new_point += -0.7 * np.exp(-((t[-1]-0.34)/0.01)**2)
                new_point += 0.2 * np.sin(2 * np.pi * 1.5 * (t[-1]-0.5))
                new_point += 0.05 * np.random.randn()
                ecg_buffer.pop(0)
                ecg_buffer.append(new_point)
                line2.set_ydata(ecg_buffer)
                ax2.figure.canvas.draw()
                win.after(50, update_ecg)
            update_ecg()
            # ====== 下方按钮区 ======
            btn_frame = tk.Frame(win, bg="#f6faff")
            btn_frame.pack(pady=10)
            def refresh_vitals():
                # 随机刷新体征
                vitals['心率'].append(random.randint(60, 100))
                vitals['血压'].append(f"{random.randint(110, 130)}/{random.randint(70, 85)}")
                vitals['血氧'].append(random.randint(95, 100))
                vitals['呼吸频率'].append(random.randint(12, 20))
                vitals['体温'].append(round(random.uniform(36.0, 37.5), 1))
                for k in card_labels:
                    card_labels[k].config(text=str(vitals[k][-1]))
                # 更新心率曲线
                line1.set_data(list(range(len(vitals['心率']))), vitals['心率'])
                ax1.set_xlim(0, max(10, len(vitals['心率'])))
                ax1.set_ylim(40, 120)
                ax1.figure.canvas.draw()
                # 更新心电图（不再整体刷新，由update_ecg动态流动）
            def export_data():
                import csv
                from tkinter import filedialog
                file_path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV files', '*.csv')])
                if file_path:
                    with open(file_path, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.writer(f)
                        writer.writerow(['时间点', '心率', '血压', '血氧', '呼吸频率', '体温'])
                        for i in range(len(vitals['心率'])):
                            writer.writerow([
                                i+1,
                                vitals['心率'][i],
                                vitals['血压'][i],
                                vitals['血氧'][i],
                                vitals['呼吸频率'][i],
                                vitals['体温'][i]
                            ])
            def signal_ml():
                pass  # 预留信号处理/机器学习回调
            btn_refresh = tk.Button(btn_frame, text="刷新", font=("微软雅黑", 12), command=refresh_vitals, bg="#4a90e2", fg="white", relief="flat")
            btn_export = tk.Button(btn_frame, text="导出数据", font=("微软雅黑", 12), command=export_data, bg="#43a047", fg="white", relief="flat")
            btn_ml = tk.Button(btn_frame, text="信号处理/机器学习", font=("微软雅黑", 12), command=signal_ml, bg="#8e24aa", fg="white", relief="flat")
            btn_refresh.pack(side=tk.LEFT, padx=30, ipadx=8, ipady=2)
            btn_export.pack(side=tk.LEFT, padx=30, ipadx=8, ipady=2)
            btn_ml.pack(side=tk.LEFT, padx=30, ipadx=8, ipady=2)
            # 自动定时刷新
            def auto_refresh():
                refresh_vitals()
                win.after(5000, auto_refresh)
            win.after(5000, auto_refresh)
        frame.bind("<Button-1>", open_vitals_monitor_window)
        label.bind("<Button-1>", open_vitals_monitor_window)
# 添加底部时间显示
time_label = tk.Label(root, font=("微软雅黑", 14))
time_label.grid(row=5, column=0, columnspan=2, pady=(0, 10), sticky="s")
def update_time():
    current_time = time.strftime("%Y-%m-%d %H:%M:%S")
    info = "AIGC设计单位：河南工程学院（计算机学院，理学院）"
    time_label.config(text=f"{info}    当前时间：{current_time}")
    root.after(1000, update_time)
update_time()
# 使网格自适应窗口大小
root.rowconfigure(0, weight=0)  # 标题
for i in range(1, 5):  # 1-4行为内容
    root.rowconfigure(i, weight=1)
root.rowconfigure(5, weight=0)  # 时间
for j in range(2):
    root.columnconfigure(j, weight=1)
# 新增：循环结束后，确保"术中导航系统"frame/label绑定正确
for m, f, l in frames_labels:
    if m == "术中导航系统":
        f.bind("<Button-1>", open_navigation_window)
        l.bind("<Button-1>", open_navigation_window)
root.mainloop()