import re

with open("settings_dialog.py", "r") as f:
    content = f.read()

# Add get_text, is_rtl to imports
content = re.sub(
    r'from config import save_config',
    'from config import save_config\nfrom i18n import get_text, is_rtl',
    content
)

# Apply get_text to strings
strings_to_replace = [
    ('⚙  إعدادات Meeting AI', '⚙  Settings'),
    ('الإعدادات — Meeting AI', 'Settings — Meeting AI'),
    ('🔑 المفاتيح', '🔑 Keys'),
    ('🤖 النموذج', '🤖 Model'),
    ('🎨 المظهر', '🎨 Appearance'),
    ('📝 التعليمات', '📝 Prompt'),
    ('❤️ الدعم', '❤️ Donate'),
    ('⚖️ الشروط', '⚖️ Terms'),
    ('💾 حفظ وتطبيق', '💾 Save & Apply'),
    ('إلغاء', 'Cancel'),
    ('إظهار', 'Show'),
    ('🔌 اختبر الاتصال', '🔌 Test Connection'),
    ('⏳ جارٍ الاختبار...', '⏳ Testing...'),
    ('✅ الاتصال ناجح', '✅ Connection Successful'),
    ('❌ مفتاح غير صالح', '❌ Invalid Key'),
    ('❌ تعذّر الاتصال بالإنترنت', '❌ Connection Failed'),
    ('المزوّد:', 'Provider:'),
    ('موديل OpenAI:', 'OpenAI Model:'),
    ('موديل Ollama:', 'Ollama Model:'),
    ('تحويل الكلام إلى نص (STT)', 'Speech-to-Text (STT)'),
    ('موديل Whisper (محلي):', 'Whisper Model (Local):'),
    ('لغة الإدخال:', 'Input Language:'),
    ('الذكاء الاصطناعي', 'AI'),
    ('auto — تلقائي', 'auto — Auto'),
    ('ar — عربي', 'ar — Arabic'),
    ('en — إنجليزي', 'en — English'),
    ('ar+en — مزيج', 'ar+en — Mixed'),
    ('حجم الخط:', 'Font Size:'),
    ('الثيم:', 'Theme:'),
    ('الشفافية (30-100%):', 'Opacity (30-100%):'),
    ('خصّص تعليمات النموذج. هذا يتيح لك إضافة سياق عن خبرتك أو نوع المقابلة.', 'Customize the model prompt...'),
    ('اكتب تعليمات النموذج هنا...', 'اكتب تعليمات النموذج هنا...'), # not in i18n
    ('↺ استعادة الإعدادات الافتراضية', '↺ Restore Default'),
    ('شكراً لدعمك ❤️', 'Thank you for your support ❤️'),
    ('هذا التطبيق مجاني ومفتوح المصدر.\\nإذا وجدته مفيداً، يمكنك دعم تطويره بأي مبلغ تراه مناسباً.', 'This tool is free and open source.\\nIf you find it useful, you can support its development.'),
    ('🔗 فتح', '🔗 Open'),
    ('📋 نسخ', '📋 Copy'),
    ('📋 نسخ IBAN', '📋 Copy'),
    ('تحويل بنكي / IBAN', 'Bank / IBAN'),
    ('ℹ️  روابط الدعم تُحفظ محلياً ولا تُرسَل لأي جهة.', 'ℹ️  روابط الدعم تُحفظ محلياً ولا تُرسَل لأي جهة.'), # skip
    ('أقرّ بقراءة وقبول هذه الشروط', 'I have read and accept these terms'),
    ('مرحباً بك — Meeting AI', 'Welcome — Meeting AI'),
    ('مساعد المقابلات الذكي', 'Smart Interview Assistant'),
    ('أقرّ بقراءة وقبول هذه الشروط وإخلاء المسؤولية', 'I have read and accept these terms'),
    ('بدء الاستخدام ✓', 'Start ✓'),
    ('خروج', 'Exit'),
]

for old_s, new_s in strings_to_replace:
    # Safely replace only exact matches inside quotes
    if new_s in ("اكتب تعليمات النموذج هنا...", "ℹ️  روابط الدعم تُحفظ محلياً ولا تُرسَل لأي جهة."):
        continue
    escaped_old = re.escape(old_s)
    content = re.sub(
        f'"{escaped_old}"',
        f'get_text("{new_s}")',
        content
    )


# Adjust Qt.RightToLeft vs Qt.LeftToRight dynamically
content = re.sub(
    r'\.setLayoutDirection\(Qt\.RightToLeft\)',
    '.setLayoutDirection(Qt.RightToLeft if is_rtl() else Qt.LeftToRight)',
    content
)

# For the settings dialog alignment
content = re.sub(
    r'\.setAlignment\(Qt\.AlignRight\)',
    '.setAlignment(Qt.AlignRight if is_rtl() else Qt.AlignLeft)',
    content
)

# Also need to add the "Application Language" setting
# Find "self.theme_combo" inside _tab_appearance
app_lang_snippet = r'''        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["dark", "light"])
        self.theme_combo.setCurrentText(self.config.get("theme", "dark"))
        fl.addRow(get_text("Theme:"), self.theme_combo)

        # Application Language
        self.app_lang_combo = QComboBox()
        langs_ui = [(get_text("English"), "en"), (get_text("Arabic"), "ar")]
        for label, val in langs_ui:
            self.app_lang_combo.addItem(label, val)
        cur_app_lang = self.config.get("app_language", "en")
        idx_app_lang = next((i for i in range(self.app_lang_combo.count())
                    if self.app_lang_combo.itemData(i) == cur_app_lang), 0)
        self.app_lang_combo.setCurrentIndex(idx_app_lang)
        fl.addRow(get_text("Application Language:"), self.app_lang_combo)'''

content = re.sub(
    r'        self\.theme_combo = QComboBox\(\).*?fl\.addRow\(get_text\("Theme:"\), self\.theme_combo\)',
    app_lang_snippet,
    content,
    flags=re.DOTALL
)

# Remember to save the setting
save_snippet = r'''        self.config["theme"] = self.theme_combo.currentText()
        self.config["app_language"] = self.app_lang_combo.currentData()'''

content = re.sub(
    r'        self\.config\["theme"\] = self\.theme_combo\.currentText\(\)',
    save_snippet,
    content
)

# Handle string formatting in _tab_donation:
content = re.sub(
    r'        desc = QLabel\(\n            "هذا التطبيق مجاني ومفتوح المصدر.\\n"\n            "إذا وجدته مفيداً، يمكنك دعم تطويره بأي مبلغ تراه مناسباً."\n        \)',
    '        desc = QLabel(get_text("This tool is free and open source.") + "\\n" + get_text("If you find it useful, you can support its development."))',
    content
)

# Handle info string
content = re.sub(
    r'        info = QLabel\(\n            "ℹ️  مفاتيح API تُحفظ محلياً فقط على جهازك ولا تُرسَل لأي خادم خارجي."\n        \)',
    '        info = QLabel(get_text("ℹ️  API keys are saved locally."))',
    content
)

with open("settings_dialog_refactored.py", "w") as f:
    f.write(content)

