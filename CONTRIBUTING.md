# Contributing · المساهمة

English and Arabic issues and pull requests are welcome. Describe the affected skin, display count, Windows build, and what you verified. Keep unrelated changes out of the patch.

- Run `python -B -m unittest discover -s tests -v` and `powershell.exe -NoProfile -File tests/test_setup.ps1`.
- Keep Rainmeter INI, INC and Lua files UTF-16 LE with BOM. Preserve the RTL Arabic layout and shared Liquid Glass styles.
- Test installation and removal in a disposable Sandbox with a read-only package mapping and a separate results folder.

نرحّب بالبلاغات وطلبات المراجعة بالعربية والإنجليزية. اذكر الواجهة المتأثرة وإصدار ويندوز وعدد الشاشات وكيف اختبرت التغيير. اختبر التثبيت والإزالة في بيئة معزولة واحتفظ بترميز UTF-16 LE لملفات Rainmeter.
