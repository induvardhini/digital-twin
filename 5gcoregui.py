import socket
import threading
import re
import tkinter as tk
from tkinter import ttk

# ===== Server Config =====
SERVER_IP = "192.168.1.2"  # PC1 IP
SERVER_PORT = 9000

# ===== Regex Patterns =====
imsi_re = re.compile(r"suci.*?(\d{10,15})")
guti_re = re.compile(r"5G-S_GUTI\[(.*?)\]")
tac_re = re.compile(r"TAC\[(\d+)\]")

# ===== Data Structures =====
registered_ues = {}  # IMSI -> {GUTI, STATE}
dereg_events = []    # list of deregistered IMSIs

# ===== Parse AMF log lines =====
def parse_amf_line(line):
    global registered_ues, dereg_events
    line = line.strip()

    # Detect new UE
    if "[amf]" in line and "Known UE" in line:
        imsi_match = imsi_re.search(line)
        guti_match = guti_re.search(line)
        if imsi_match:
            imsi = imsi_match.group(1)
            guti = guti_match.group(1) if guti_match else "N/A"
            registered_ues[imsi] = {"GUTI": guti, "STATE": "ACTIVE"}

    # Detect UE state change (example: IDLE)
    if "[amf]" in line and "Unknown UE" in line:
        imsi_match = imsi_re.search(line)
        if imsi_match:
            imsi = imsi_match.group(1)
            registered_ues[imsi] = {"GUTI": "N/A", "STATE": "IDLE"}

    # Deregistration events
    if "[amf]" in line and "Deregistered" in line:
        imsi_match = imsi_re.search(line)
        if imsi_match:
            imsi = imsi_match.group(1)
            if imsi in registered_ues:
                registered_ues[imsi]["STATE"] = "DEREGISTERED"
            dereg_events.append(imsi)

# ===== GUI =====
root = tk.Tk()
root.title("AMF Dashboard")
root.geometry("700x500")

# Labels for counts
registered_label = tk.Label(root, text="REGISTERED UEs: 0", font=("Arial", 12))
registered_label.pack(pady=5)

active_label = tk.Label(root, text="ACTIVE UEs: 0", font=("Arial", 12))
active_label.pack(pady=5)

# Treeview for IMSI, GUTI, STATE
tree = ttk.Treeview(root, columns=("IMSI", "GUTI", "STATE"), show="headings")
tree.heading("IMSI", text="IMSI")
tree.heading("GUTI", text="GUTI")
tree.heading("STATE", text="STATE")
tree.pack(fill=tk.BOTH, expand=True, pady=10)

# Deregistration events
dereg_label = tk.Label(root, text="DEREG EVENTS", font=("Arial", 12, "bold"))
dereg_label.pack(pady=5)

dereg_tree = ttk.Treeview(root, columns=("IMSI",), show="headings", height=5)
dereg_tree.heading("IMSI", text="IMSI")
dereg_tree.pack(fill=tk.X, pady=5)

# ===== GUI Update =====
def update_gui():
    registered_count = sum(1 for ue in registered_ues.values() if ue["STATE"] != "DEREGISTERED")
    active_count = sum(1 for ue in registered_ues.values() if ue["STATE"] == "ACTIVE")
    registered_label.config(text=f"REGISTERED UEs: {registered_count}")
    active_label.config(text=f"ACTIVE UEs: {active_count}")

    # Update UE Treeview
    for i in tree.get_children():
        tree.delete(i)
    for imsi, info in registered_ues.items():
        tree.insert("", tk.END, values=(imsi, info["GUTI"], info["STATE"]))

    # Update dereg events
    for i in dereg_tree.get_children():
        dereg_tree.delete(i)
    for imsi in dereg_events[-10:]:  # show last 10 dereg events
        dereg_tree.insert("", tk.END, values=(imsi,))

    root.after(1000, update_gui)

# ===== Log Receiving Thread =====
def receive_logs(sock):
    buffer = ""
    while True:
        try:
            data = sock.recv(4096)
            if not data:
                break
            buffer += data.decode(errors="ignore")
            lines = buffer.split("\n")
            buffer = lines[-1]  # keep incomplete line
            for line in lines[:-1]:
                parse_amf_line(line)
        except Exception as e:
            print("Connection lost:", e)
            break

# ===== Main =====
def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((SERVER_IP, SERVER_PORT))
        print("Connected to log server")
    except Exception as e:
        print("Could not connect:", e)
        return

    threading.Thread(target=receive_logs, args=(sock,), daemon=True).start()
    root.after(1000, update_gui)
    root.mainloop()

if __name__ == "__main__":
    main()
    
