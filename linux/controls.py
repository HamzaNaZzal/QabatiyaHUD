"""Bilingual GTK controls shared by the window and the desktop indicator."""

from gi.repository import Gtk

LABELS = {
    "settings": ("Settings", "الإعدادات"),
    "show": ("Show or hide HUD", "إظهار أو إخفاء الواجهة"),
    "refresh": ("Refresh", "تحديث"),
    "monitor": ("Open another monitor window", "فتح نافذة لشاشة أخرى"),
    "next": ("Next wallpaper", "الخلفية التالية"),
    "restore": ("Restore previous wallpaper", "استعادة الخلفية السابقة"),
    "update": ("Check for Zorin updates", "التحقق من تحديثات زورين"),
    "diagnostics": ("Diagnostics", "التشخيص"),
    "quit": ("Quit", "خروج"),
    "invalid": ("The settings or file could not be loaded.", "تعذّر تحميل الإعدادات أو الملف."),
    "save": ("Save", "حفظ"),
    "cancel": ("Cancel", "إلغاء"),
    "export": ("Export portable settings", "تصدير الإعدادات القابلة للنقل"),
    "import": ("Restore settings from backup", "استعادة الإعدادات من النسخة الاحتياطية"),
    "ok": ("Close", "إغلاق"),
    "unavailable": ("This desktop feature is unavailable.", "هذه الميزة غير متاحة في جلسة سطح المكتب."),
    "latest": ("You are running the latest available Zorin build.", "تستخدم أحدث إصدار متاح لزورين."),
    "failed": ("The operation did not complete.", "تعذّر إكمال العملية."),
    "online": ("Fetch prayers, weather and enabled feeds", "جلب المواقيت والطقس والمصادر المفعّلة"),
}


class Controls:
    def __init__(self, controller):
        self.controller = controller

    def text(self, key):
        return LABELS[key][self.controller.options["Language"] == "ar"]

    def label(self, english, arabic):
        return arabic if self.controller.options["Language"] == "ar" else english

    def menu(self):
        controller = self.controller
        menu = Gtk.Menu()
        actions = (
            ("show", controller.toggle), ("settings", self.preferences), ("refresh", controller.tick),
            *((("monitor", controller.new_manual_window),) if controller.kind == "wayland" and not controller.layer else ()),
            ("next", lambda: controller.wallpaper_action(True)), ("restore", controller.restore_wallpaper),
            ("update", controller.check_updates), ("diagnostics", controller.show_diagnostics),
            ("quit", controller.app.quit),
        )
        for key, action in actions:
            item = Gtk.MenuItem(label=self.text(key))
            item.connect("activate", lambda _item, run=action: run())
            menu.append(item)
        menu.show_all()
        return menu

    def message(self, body, *, error=False):
        controller = self.controller
        dialog = Gtk.MessageDialog(
            transient_for=controller.parent(), modal=True,
            message_type=Gtk.MessageType.ERROR if error else Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.CLOSE,
            text=body,
        )
        dialog.run()
        dialog.destroy()

    def file(self, title, action, parent):
        chooser = Gtk.FileChooserDialog(title=title, transient_for=parent, action=action)
        chooser.set_local_only(True)
        chooser.add_buttons(self.text("cancel"), Gtk.ResponseType.CANCEL,
                            self.text("ok") if action != Gtk.FileChooserAction.SAVE else self.text("save"),
                            Gtk.ResponseType.OK)
        if action == Gtk.FileChooserAction.SAVE:
            chooser.set_do_overwrite_confirmation(True)
            chooser.set_current_name("qabatiya-settings.json")
        path = chooser.get_filename() if chooser.run() == Gtk.ResponseType.OK else None
        chooser.destroy()
        return path

    def preferences(self):
        controller = self.controller
        dialog = Gtk.Dialog(title=self.text("settings"), transient_for=controller.parent(), modal=True)
        dialog.set_default_size(565, 640)
        dialog.set_direction(Gtk.TextDirection.RTL if controller.options["Language"] == "ar" else Gtk.TextDirection.LTR)
        dialog.add_buttons(self.text("cancel"), Gtk.ResponseType.CANCEL, self.text("save"), Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box.pack_start(scroller, True, True, 0)
        grid = Gtk.Grid(column_spacing=16, row_spacing=8, margin=15)
        scroller.add(grid)
        fields = []
        row = 0

        def field(label, widget, key, extract):
            nonlocal row
            title = Gtk.Label(label=label, xalign=0)
            grid.attach(title, 0, row, 1, 1)
            grid.attach(widget, 1, row, 1, 1)
            fields.append((key, extract))
            row += 1

        values = controller.options

        def entry(label, key, folder=False, file=False):
            widget = Gtk.Entry(text=values[key], hexpand=True)
            if folder or file:
                line = Gtk.Box(spacing=4)
                line.pack_start(widget, True, True, 0)
                browse = Gtk.Button(label="…")
                line.pack_end(browse, False, False, 0)
                action = Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.OPEN

                def select(_):
                    selected = self.file(label, action, dialog)
                    if selected:
                        widget.set_text(selected)

                browse.connect("clicked", select)
                field(label, line, key, widget.get_text)
            else:
                field(label, widget, key, widget.get_text)

        def choice(label, key, options):
            widget = Gtk.ComboBoxText()
            for value, name in options:
                widget.append(str(value), name)
            widget.set_active_id(str(values[key]))
            field(label, widget, key, widget.get_active_id if type(values[key]) is str
                  else lambda: int(widget.get_active_id()))

        def toggle(label, key):
            widget = Gtk.Switch(active=values[key], halign=Gtk.Align.START)
            field(label, widget, key, widget.get_active)

        def spin(label, key, low, high, step, digits):
            widget = Gtk.SpinButton.new_with_range(low, high, step)
            widget.set_digits(digits)
            widget.set_value(values[key])
            field(label, widget, key, widget.get_value if digits else widget.get_value_as_int)

        label = self.label
        choice(label("Language", "اللغة"), "Language", (("ar", "العربية"), ("en", "English")))
        entry(label("City (blank uses Qabatiya)", "المدينة (الافتراضية قباطية)"), "City")
        toggle(self.text("online"), "Online")
        choice(label("Prayer method", "طريقة حساب الصلاة"), "Method",
               ((0, label("City default", "حسب المدينة")), (2, "ISNA"), (3, "MWL"), (4, "Umm Al-Qura"),
                (5, "Egyptian"), (8, "Gulf"), (23, "Palestine")))
        choice(label("Appearance", "المظهر"), "Appearance",
               (("glass", label("Liquid Glass", "الزجاج السائل")), ("auto", label("Follow desktop", "حسب النظام")),
                ("light", label("Light", "فاتح")), ("dark", label("Dark", "داكن"))))
        spin(label("Scale", "حجم الواجهة"), "Scale", .5, 1.4, .05, 2)
        toggle(label("Position on supported desktops", "التموضع على الأسطح المدعومة"), "AutoLayout")
        toggle(label("Start at login", "البدء عند تسجيل الدخول"), "AutoStart")
        toggle(label("Prayer notifications", "إشعارات الصلاة"), "PrayerNotifications")
        entry(label("Adhan WAV file", "ملف الأذان بصيغة WAV"), "AdhanWav", file=True)
        toggle(label("Rotate wallpaper", "تدوير الخلفية"), "WallpaperEnabled")
        spin(label("Wallpaper interval (seconds)", "مدة الخلفية بالثواني"), "WallpaperSeconds", 120, 86400, 60, 0)
        entry(label("Local wallpaper folder", "مجلد الخلفيات المحلي"), "WallpaperFolder", folder=True)
        toggle(label("Gaming mode", "وضع الألعاب"), "GamingMode")
        toggle(label("Save power on battery", "توفير الطاقة على البطارية"), "BatterySaving")
        choice(label("Verse interval", "مدة عرض الآية"), "VerseMode",
               (("daily", label("Daily", "يومياً")), ("3min", label("Every three minutes", "كل ثلاث دقائق"))))
        entry(label("Match teams separated by |", "الفرق مفصولة بعلامة |"), "MatchTeams")
        flags = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        widgets = {}
        for key, english, arabic in (
            ("verse", "Verse and hadith", "آية وحديث"), ("year", "Year progress", "أيام السنة"),
            ("matches", "Football fixtures", "مباريات كرة القدم"), ("markets", "Markets", "الأسواق"),
        ):
            item = Gtk.CheckButton(label=label(english, arabic), active=key in values["Widgets"])
            flags.pack_start(item, False, False, 0)
            widgets[key] = item
        field(label("Optional widgets", "واجهات إضافية"), flags, "Widgets",
              lambda: [key for key, item in widgets.items() if item.get_active()])

        def transfer(importing):
            action = Gtk.FileChooserAction.OPEN if importing else Gtk.FileChooserAction.SAVE
            path = self.file(self.text("import" if importing else "export"), action, dialog)
            if not path:
                return
            try:
                if importing:
                    restored = controller.state.import_file(path)
                    for key in ("City", "WallpaperFolder", "AdhanWav"):
                        if not restored[key]:
                            restored[key] = controller.options[key]
                    controller.apply_settings(restored)
                    dialog.response(Gtk.ResponseType.CANCEL)
                else:
                    controller.state.export(path, {key: extract() for key, extract in fields})
            except (OSError, ValueError):
                self.message(self.text("invalid"), error=True)

        buttons = Gtk.Box(spacing=6, margin=8)
        box.pack_start(buttons, False, False, 0)
        for key in ("export", "import"):
            button = Gtk.Button(label=self.text(key))
            button.connect("clicked", lambda _button, value=key: transfer(value == "import"))
            buttons.pack_start(button, False, False, 0)
        dialog.show_all()
        while dialog.run() == Gtk.ResponseType.OK:
            try:
                controller.apply_settings({key: extract() for key, extract in fields})
            except (OSError, ValueError):
                self.message(self.text("invalid"), error=True)
            else:
                break
        dialog.destroy()
