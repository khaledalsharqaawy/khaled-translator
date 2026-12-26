import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "payload"))
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import td_gui as G, td_core as C
def pump(n=1.0):
    t=time.time()
    while time.time()-t<n:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(0.02)
def run(a):
    w = G.Win(a); w.present(); pump(0.5)
    C.speak = lambda *a, **k: True
    w.t_in.get_buffer().set_text("Hello, how are you today?")
    w.t_dst.set_active_id("ar")
    w.do_translate(); pump(12)
    print("RESULT:", G.get_text(w.t_out), "|", w.status.get_text())
    gw = w.get_window(); pb = Gdk.pixbuf_get_from_window(gw, 0, 0, gw.get_width(), gw.get_height())
    pb.savev(sys.argv[1], "png", [], [])
    w.mode.set_active_id("dictionary"); pump(0.3)
    w.d_w1.set_text("hello"); w.do_lookup(); pump(15)
    print("DICT:", G.get_text(w.d_out)[:150].replace("\n"," / "))

    w.destroy(); a.quit()
app = Gtk.Application(application_id="org.khaled.TD.shot"); app.connect("activate", run); app.run([])
