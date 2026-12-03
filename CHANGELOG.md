# Changelog · سجل التغييرات

## v0.1.1-beta

### English

- Restore and verify the previous shared Windows picture and placement. Use the saved copy if the original disappeared, and preserve a wallpaper selected independently after setup.
- Keep recovery records and HUD files when wallpaper restoration fails so uninstall can be retried. Preserve the earliest supported wallpaper backup across reinstalls.
- Add an on-demand **Check for updates** button to English and Arabic Settings. It reports available releases through GitHub without downloading or installing them.
- Validate the bundled Rainmeter configurations and documentation links. Add disposable Windows tests for native wallpaper recovery and uninstall retry.

### العربية

- استعادة صورة الخلفية المشتركة وموضعها السابقين والتحقق منهما. تُستخدم النسخة الاحتياطية عند فقد الصورة الأصلية، وتُحفظ الخلفية التي يختارها المستخدم بشكل مستقل بعد التثبيت.
- الاحتفاظ بسجل الاسترداد وملفات الواجهة إذا تعذّرت استعادة الخلفية، لتتمكن من إعادة محاولة الإزالة. تُحفظ أقدم نسخة احتياطية مدعومة عند إعادة التثبيت.
- إضافة زر **التحقق من التحديثات** إلى الإعدادات بالعربية والإنجليزية. يعرض الزر الإصدارات المتوفرة على GitHub عند الطلب، دون تنزيلها أو تثبيتها.
- التحقق من ملفات إعداد Rainmeter وروابط الوثائق، وإضافة اختبارات على بيئة ويندوز مؤقتة لاستعادة الخلفية وإعادة محاولة الإزالة.

## v0.1.0-beta

- Bilingual setup, removal, preferences, and documentation.
- Verified dependency downloads, a recovery journal, ownership-aware removal, and recalculated display placement.
- Offline backend tests, Windows CI, and beta ZIP packaging.

- دعم العربية والإنجليزية في التثبيت والإزالة والإعدادات والوثائق.
- التحقق من المتطلبات، وتسجيل الاسترداد، والإزالة الآمنة، وضبط المواضع حسب الشاشات.
- اختبارات دون اتصال وفحوص ويندوز وحزمة إصدار تجريبية.
