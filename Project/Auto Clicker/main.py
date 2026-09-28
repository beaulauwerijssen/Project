import customtkinter
import pyautogui
import threading
import time
import keyboard

is_clicking = False

def autoclick_loop():
    global is_clicking
    while is_clicking:

        try:
            cps = float(cps_entry.get())
            delay = 1.0 / cps if cps > 0 else 0.1
        except ValueError:
            delay = 0.1

        pyautogui.click()
        time.sleep(delay)

def start_clicking():
    global is_clicking

    if is_clicking:
        return

    is_clicking = True
    start_button.configure(state="disabled")
    stop_button.configure(state="normal")

    click_thread = threading.Thread(target=autoclick_loop, daemon=True)
    click_thread.start()


def stop_clicking():
    global is_clicking

    if not is_clicking:
        return

    is_clicking = False
    start_button.configure(state="normal")
    stop_button.configure(state="disabled")


def toggle_clicking():
    if is_clicking:
        stop_clicking()
    else:
        start_clicking()


def listen_for_hotkey():
    current_key = ""
    while True:
        new_key = key_entry.get().strip().lower()
        
        if new_key and new_key != current_key:
            try:
                if current_key:
                    keyboard.remove_hotkey(current_key)
                keyboard.add_hotkey(new_key, toggle_clicking)
                current_key = new_key
            except Exception:
                pass
        
        time.sleep(0.5)

app = customtkinter.CTk()
app.title("Auto Clicker")
app.geometry("400x320")
cps_label = customtkinter.CTkLabel(app, text="Kliks per seconde (CPS):")
cps_label.pack(pady=(15, 0))

cps_entry = customtkinter.CTkEntry(app, placeholder_text="10")
cps_entry.insert(0, "10")  
cps_entry.pack(pady=(0, 10))

key_label = customtkinter.CTkLabel(app, text="Sneltoets (bijv. f6, x, space):")
key_label.pack(pady=(5, 0))

key_entry = customtkinter.CTkEntry(app, placeholder_text="f6")
key_entry.insert(0, "f6")  
key_entry.pack(pady=(0, 15))

start_button = customtkinter.CTkButton(app, text="Start Auto Clicker", command=start_clicking, fg_color="#1f538d")
start_button.pack(pady=(0, 5))

stop_button = customtkinter.CTkButton(app, text="Stop Auto Clicker", command=stop_clicking, fg_color="red")
stop_button.pack(pady=(0, 10))
stop_button.configure(state="disabled")

hotkey_thread = threading.Thread(target=listen_for_hotkey, daemon=True)
hotkey_thread.start()

app.mainloop()