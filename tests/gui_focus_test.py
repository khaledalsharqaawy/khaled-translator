import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "payload"))
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
import td_gui as G

out = {}
def nm(f):
    x = f
    while x is not None and not isinstance(x, Gtk.ComboBox):
        x = x.get_parent()
    if x is not None:
        f = x
    return f.get_accessible().get_name()

def run(a):
    w = G.Win(a)
    w.present()
    for _ in range(50):
        while Gtk.events_pending(): Gtk.main_iteration()
    def chain(start):
        names = []
        start.grab_focus()
        while Gtk.events_pending(): Gtk.main_iteration()
        
        for _ in range(14):
            f = w.get_focus()
            if f is None: break
            names.append(nm(f))
            w.child_focus(Gtk.DirectionType.TAB_FORWARD)
            if nm(w.get_focus()) == names[0]: break
        return names
    out["tr"] = chain(w.mode)
    w.mode.set_active_id("dictionary")
    while Gtk.events_pending(): Gtk.main_iteration()
    out["mode_after"] = w.stack.get_visible_child_name()
    out["dict"] = chain(w.mode)
    # shift+tab from first field goes back to the combo
    w.d_w1.grab_focus(); w.child_focus(Gtk.DirectionType.TAB_BACKWARD)
    out["back"] = nm(w.get_focus())
    w.destroy(); a.quit()
app = Gtk.Application(application_id="org.khaled.TD.test")
app.connect("activate", run); app.run([])
print(json.dumps(out, ensure_ascii=False, indent=1))
