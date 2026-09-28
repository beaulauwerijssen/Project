import customtkinter as ctk

window = ctk.CTk()
window.title("test")
window.geometry("400x320")
button = ctk.CTkButton(
    window,
    text="nigel is de allerbeste "
)

button.pack()
window.mainloop()