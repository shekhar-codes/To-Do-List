import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import json
from datetime import datetime
import os

DATA_FILE = "tasks.json"

# -------------------------
# Helper functions
# -------------------------
def parse_date(date_str):
    """Try to parse YYYY-MM-DD. Return string if valid else empty string."""
    if not date_str:
        return ""
    try:
        dt = datetime.strptime(date_str.strip(), "%Y-%m-%d")
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return ""

def today_str():
    return datetime.today().strftime("%Y-%m-%d")

# -------------------------
# Task store & persistence
# -------------------------
class TaskStore:
    def __init__(self, filename=DATA_FILE):
        self.filename = filename
        self.tasks = []  # list of dicts, each: {id, title, due, priority, done, created}

    def load(self):
        if os.path.exists(self.filename):
            try:
                with open(self.filename, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # Basic validation
                    if isinstance(data, list):
                        self.tasks = data
                    else:
                        self.tasks = []
            except Exception:
                self.tasks = []
        else:
            self.tasks = []

    def save(self):
        try:
            with open(self.filename, "w", encoding="utf-8") as f:
                json.dump(self.tasks, f, indent=2, ensure_ascii=False)
        except Exception as e:
            messagebox.showerror("Save Error", f"Could not save tasks:\n{e}")

    def add_task(self, title, due="", priority="Medium"):
        if not title.strip():
            raise ValueError("Task title cannot be empty.")
        task = {
            "id": int(datetime.now().timestamp() * 1000),
            "title": title.strip(),
            "due": parse_date(due),
            "priority": priority,
            "done": False,
            "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        self.tasks.append(task)
        self.save()
        return task

    def update_task(self, task_id, **kwargs):
        for t in self.tasks:
            if t["id"] == task_id:
                t.update(kwargs)
                # Ensure due is normalized
                if "due" in kwargs:
                    t["due"] = parse_date(kwargs.get("due", ""))
                self.save()
                return t
        raise KeyError("Task not found")

    def remove_task(self, task_id):
        before = len(self.tasks)
        self.tasks = [t for t in self.tasks if t["id"] != task_id]
        if len(self.tasks) != before:
            self.save()
            return True
        return False

    def clear_completed(self):
        before = len(self.tasks)
        self.tasks = [t for t in self.tasks if not t.get("done", False)]
        if len(self.tasks) != before:
            self.save()
            return True
        return False

    def get_all(self):
        return list(self.tasks)

# -------------------------
# GUI Application
# -------------------------
class TodoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("To-Do List — shekhar's app")
        # Minimum size
        self.root.minsize(740, 420)

        # Styles
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("Treeview", rowheight=24)

        # Store
        self.store = TaskStore()
        self.store.load()

        # Search & controls frame
        self.top_frame = ttk.Frame(root, padding=(10, 8))
        self.top_frame.pack(fill="x")

        self._build_controls(self.top_frame)

        # Treeview (task list)
        self.tree = ttk.Treeview(root, columns=("title", "due", "priority", "status"), show="headings", selectmode="browse")
        self.tree.heading("title", text="Task")
        self.tree.heading("due", text="Due (YYYY-MM-DD)")
        self.tree.heading("priority", text="Priority")
        self.tree.heading("status", text="Status")
        self.tree.column("title", width=360, anchor="w")
        self.tree.column("due", width=120, anchor="center")
        self.tree.column("priority", width=100, anchor="center")
        self.tree.column("status", width=100, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=10, pady=(0,10))

        # Scrollbar
        vsb = ttk.Scrollbar(root, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.place(in_=self.tree, relx=1.0, rely=0, relheight=1.0, bordermode="outside", x=-2)

        # Bottom buttons
        self.bottom_frame = ttk.Frame(root, padding=(10, 6))
        self.bottom_frame.pack(fill="x")
        self._build_bottom(self.bottom_frame)

        # Bindings
        self.tree.bind("<Double-1>", self.on_double_click)
        self.tree.bind("<Button-3>", self.on_right_click)  # right-click menu
        root.bind("<Control-s>", lambda e: self.action_save())
        root.bind("<Control-q>", lambda e: root.quit())

        # Right-click menu
        self.menu = tk.Menu(root, tearoff=0)
        self.menu.add_command(label="Edit", command=self.context_edit)
        self.menu.add_command(label="Remove", command=self.context_remove)
        self.menu.add_separator()
        self.menu.add_command(label="Toggle Complete", command=self.context_toggle)

        # Load initial tasks into tree
        self.filtered = None  # None means show all
        self.refresh_tree()

    # -------------------------
    # Build UI pieces
    # -------------------------
    def _build_controls(self, parent):
        # Add entry
        ttk.Label(parent, text="Task:").pack(side="left", padx=(0,6))
        self.entry_task = ttk.Entry(parent)
        self.entry_task.pack(side="left", fill="x", expand=True, padx=(0,8))

        ttk.Label(parent, text="Due:").pack(side="left", padx=(0,6))
        self.entry_due = ttk.Entry(parent, width=12)
        self.entry_due.pack(side="left", padx=(0,8))
        self.entry_due.insert(0, "")  # hint user to use YYYY-MM-DD

        ttk.Label(parent, text="Priority:").pack(side="left", padx=(0,6))
        self.combo_priority = ttk.Combobox(parent, values=["Low", "Medium", "High"], width=8, state="readonly")
        self.combo_priority.set("Medium")
        self.combo_priority.pack(side="left")

        self.btn_add = ttk.Button(parent, text="Add Task", command=self.action_add)
        self.btn_add.pack(side="left", padx=(8,0))

        # Search box
        ttk.Label(parent, text="   Search:").pack(side="left", padx=(12,6))
        self.entry_search = ttk.Entry(parent, width=20)
        self.entry_search.pack(side="left")
        self.entry_search.bind("<KeyRelease>", lambda e: self.action_search())

    def _build_bottom(self, parent):
        self.btn_edit = ttk.Button(parent, text="Edit", command=self.action_edit)
        self.btn_edit.pack(side="left")

        self.btn_remove = ttk.Button(parent, text="Remove", command=self.action_remove)
        self.btn_remove.pack(side="left", padx=(6,0))

        self.btn_toggle = ttk.Button(parent, text="Toggle Complete", command=self.action_toggle)
        self.btn_toggle.pack(side="left", padx=(6,0))

        self.btn_clear = ttk.Button(parent, text="Clear Completed", command=self.action_clear_completed)
        self.btn_clear.pack(side="left", padx=(6,0))

        # Spacer
        ttk.Label(parent, text="").pack(side="left", expand=True)

        self.btn_save = ttk.Button(parent, text="Save", command=self.action_save)
        self.btn_save.pack(side="right")
        self.btn_load = ttk.Button(parent, text="Load", command=self.action_load)
        self.btn_load.pack(side="right", padx=(6,0))

        # Sort options
        ttk.Label(parent, text="Sort by:").pack(side="right", padx=(0,6))
        self.combo_sort = ttk.Combobox(parent, values=["Default", "Due", "Priority", "Status", "Created"], width=12, state="readonly")
        self.combo_sort.set("Default")
        self.combo_sort.pack(side="right", padx=(0,6))
        self.combo_sort.bind("<<ComboboxSelected>>", lambda e: self.action_sort())

    # -------------------------
    # Tree helpers
    # -------------------------
    def refresh_tree(self):
        # Clear
        for i in self.tree.get_children():
            self.tree.delete(i)
        tasks = self.store.get_all()
        # Apply filter if search active
        if self.filtered is not None:
            tasks = self.filtered

        # Insert into tree
        for t in tasks:
            status = "Done" if t.get("done") else "Pending"
            title = t.get("title", "")
            due = t.get("due", "")
            priority = t.get("priority", "Medium")
            # Visual tweak: add [Done] prefix or strike? Treeview has no strike; use status column
            iid = str(t["id"])
            self.tree.insert("", "end", iid=iid, values=(title, due, priority, status))

    def get_selected_task_id(self):
        sel = self.tree.selection()
        if not sel:
            return None
        try:
            return int(sel[0])
        except Exception:
            return None

    # -------------------------
    # Actions
    # -------------------------
    def action_add(self):
        title = self.entry_task.get()
        due = self.entry_due.get().strip()
        priority = self.combo_priority.get()
        # Validation
        if not title.strip():
            messagebox.showwarning("Input needed", "Please enter a task title.")
            return
        if due and not parse_date(due):
            messagebox.showwarning("Invalid Date", "Please enter due date in YYYY-MM-DD format or leave empty.")
            return
        try:
            self.store.add_task(title=title, due=due, priority=priority)
            self.entry_task.delete(0, tk.END)
            self.entry_due.delete(0, tk.END)
            self.combo_priority.set("Medium")
            self.filtered = None
            self.entry_search.delete(0, tk.END)
            self.refresh_tree()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def action_edit(self):
        task_id = self.get_selected_task_id()
        if not task_id:
            messagebox.showinfo("Select task", "Please select a task to edit.")
            return
        # get task
        task = next((t for t in self.store.tasks if t["id"] == task_id), None)
        if not task:
            messagebox.showerror("Error", "Task not found.")
            return
        # Simple dialog prompts for fields
        new_title = simpledialog.askstring("Edit Task", "Task title:", initialvalue=task["title"], parent=self.root)
        if new_title is None:
            return  # cancelled
        new_due = simpledialog.askstring("Edit Due Date", "Due date (YYYY-MM-DD) or leave empty:", initialvalue=task.get("due", ""), parent=self.root)
        if new_due is None:
            return
        if new_due and not parse_date(new_due):
            messagebox.showwarning("Invalid Date", "Please enter due date in YYYY-MM-DD format or leave empty.")
            return
        new_priority = simpledialog.askstring("Edit Priority", "Priority (Low/Medium/High):", initialvalue=task.get("priority", "Medium"), parent=self.root)
        if new_priority is None:
            return
        if new_priority.capitalize() not in ("Low", "Medium", "High"):
            new_priority = "Medium"
        try:
            self.store.update_task(task_id, title=new_title.strip(), due=new_due.strip(), priority=new_priority.capitalize())
            self.refresh_tree()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def action_remove(self):
        task_id = self.get_selected_task_id()
        if not task_id:
            messagebox.showinfo("Select task", "Please select a task to remove.")
            return
        confirm = messagebox.askyesno("Confirm Remove", "Are you sure you want to remove the selected task?")
        if not confirm:
            return
        removed = self.store.remove_task(task_id)
        if removed:
            self.refresh_tree()
        else:
            messagebox.showerror("Error", "Could not remove task.")

    def action_toggle(self):
        task_id = self.get_selected_task_id()
        if not task_id:
            messagebox.showinfo("Select task", "Please select a task to toggle complete.")
            return
        task = next((t for t in self.store.tasks if t["id"] == task_id), None)
        if not task:
            messagebox.showerror("Error", "Task not found.")
            return
        new_state = not bool(task.get("done", False))
        self.store.update_task(task_id, done=new_state)
        self.refresh_tree()

    def action_clear_completed(self):
        if not any(t.get("done", False) for t in self.store.tasks):
            messagebox.showinfo("No completed", "There are no completed tasks.")
            return
        if messagebox.askyesno("Clear Completed", "Remove all completed tasks?"):
            self.store.clear_completed()
            self.refresh_tree()

    def action_save(self):
        self.store.save()
        messagebox.showinfo("Saved", f"Tasks saved to {self.store.filename}.")

    def action_load(self):
        if messagebox.askyesno("Load", "Load tasks from file (this will replace current list)?"):
            self.store.load()
            self.filtered = None
            self.entry_search.delete(0, tk.END)
            self.refresh_tree()

    def action_search(self):
        q = self.entry_search.get().strip().lower()
        if not q:
            self.filtered = None
        else:
            all_tasks = self.store.get_all()
            self.filtered = [t for t in all_tasks if q in t.get("title", "").lower() or q in (t.get("priority","").lower()) or q in (t.get("due","").lower())]
        self.refresh_tree()

    def action_sort(self):
        key = self.combo_sort.get()
        tasks = self.store.get_all()
        if key == "Due":
            tasks.sort(key=lambda t: t.get("due") or "9999-12-31")
        elif key == "Priority":
            order = {"High": 0, "Medium": 1, "Low": 2}
            tasks.sort(key=lambda t: order.get(t.get("priority","Medium"), 1))
        elif key == "Status":
            tasks.sort(key=lambda t: (t.get("done", False), t.get("created")), reverse=False)
        elif key == "Created":
            tasks.sort(key=lambda t: t.get("created",""), reverse=False)
        # Default or fallback: do nothing special
        # Apply sorted order to store view (but not permanently reorder underlying store)
        self.filtered = tasks
        self.refresh_tree()

    # -------------------------
    # Events & context menu
    # -------------------------
    def on_double_click(self, event):
        self.action_edit()

    def on_right_click(self, event):
        iid = self.tree.identify_row(event.y)
        if iid:
            # select item under cursor
            self.tree.selection_set(iid)
            self.menu.tk_popup(event.x_root, event.y_root)
        else:
            # click on empty area
            pass

    def context_edit(self):
        self.action_edit()

    def context_remove(self):
        self.action_remove()

    def context_toggle(self):
        self.action_toggle()

# -------------------------
# Run app
# -------------------------
def main():
    root = tk.Tk()
    app = TodoApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
