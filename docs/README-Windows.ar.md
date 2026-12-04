<div dir="rtl" lang="ar">

# دليل واجهة قباطية التقني لويندوز

<a href="../README.ar.md">دليل التثبيت المبسّط</a> · <a href="README-Windows.md">English</a>

## المتطلبات والتحقّق

تحتاج الواجهة إلى ويندوز ١٠ أو ١١ بنواة ٦٤ بت، وRainmeter بنواة ٦٤ بت، وPython 3.9 أو أحدث. يستطيع المثبّت تنزيل نسخ محدّدة والتحقّق من بصمتها. قد يتطلّب تثبيت Rainmeter لكل المستخدمين موافقة المسؤول؛ يتوقّف الإعداد عند غياب الإذن. إذا منعت سياسة ويندوز تشغيل البرامج النصية، اطلب مساعدة مسؤول الجهاز من دون تغيير إعدادات الحماية.

نزّل ملف ZIP وملف التحقّق المطابق من <a href="https://github.com/HamzaNazzal/QabatiyaHUD/releases/tag/v0.2.0-beta">صفحة إصدار ويندوز</a>. في PowerShell، من مجلّد التنزيل، نفّذ:

<pre dir="ltr">Get-FileHash .\QabatiyaHUD-v0.2.0-beta-windows.zip -Algorithm SHA256</pre>

قارِن القيمة بأول جزء في ملف <code dir="ltr">.sha256</code>. إذا اختلفت، لا تشغّل الملف. ينزّل المثبّت ٨٥ خلفية ويتحقّق منها. عند توفر المتطلبات، يمكن حساب مواقيت تقديرية دون إنترنت؛ قد لا يتوفر الطقس أو تتأخر بياناته.

## التثبيت والتحديث

فكّ الضغط وافتح <code dir="ltr">Install-Windows.cmd</code> واتبع المعالج. يحتفظ التحديث المُدار بالمواضع إلا إذا اخترت إعادة ضبطها. افتح <code dir="ltr">Settings-Windows.cmd</code> للإعدادات، أو <code dir="ltr">Tray-Windows.cmd</code> لقائمة شريط النظام.

## التثبيت اليدوي

1. ثبّت <a href="https://www.rainmeter.net/">Rainmeter</a> و<a href="https://www.python.org/downloads/windows/">Python</a>. افتح Rainmeter مرة واحدة ثم أغلقه من شريط النظام.
2. انسخ <code dir="ltr">windows/Skins/QabatiyaHUD</code> إلى <code dir="ltr">%USERPROFILE%\Documents\Rainmeter\Skins</code> أو مجلّد واجهاتك. إذا لم تكن الإضافة مثبتة، انسخ <code dir="ltr">FrostBehind.dll</code> من <code dir="ltr">windows/RainmeterData/Plugins</code> إلى <code dir="ltr">%APPDATA%\Rainmeter\Plugins</code>.
3. انسخ <code dir="ltr">windows/RainmeterData/Layouts/QabatiyaHUD_Dual</code> إلى <code dir="ltr">%APPDATA%\Rainmeter\Layouts</code>. استبدل <code dir="ltr">%USERPROFILE%</code> بمسار حسابك في ملف التخطيط مع الحفاظ على ترميز UTF-16 LE مع BOM.
4. اضبط <code dir="ltr">PythonExe</code> في <code dir="ltr">@Resources/Runtime.inc</code>. لتنزيل الخلفيات شغّل <code dir="ltr">python wallpapers/fetch_wallpapers.py</code>. للبدء دون إنترنت مع خلفيتك الحالية، اضبط <code dir="ltr">WallpaperEnabled</code> على <code dir="ltr">false</code> في <code dir="ltr">@Resources/State/preferences.json</code> وشغّل <code dir="ltr">@Resources/Scripts/update_hud.py</code> مع متغير البيئة <code dir="ltr">QABATIYAHUD_OFFLINE=1</code>.
5. شغّل Rainmeter. فعّل Controller وMonitor1 والأدوات الاختيارية لشاشة واحدة. لشاشتين، اختر التخطيط من **Manage → Layouts** واحفظه بعد ضبط المواضع.

## الإعدادات والتحكّم

- اختر المدينة من سطر الطقس أو من القائمة التي تظهر بالنقر بزر الفأرة الأيمن على الساعة أو شبكة الصلاة. اختر «تغيير الخلفية الآن» لتبديل خلفية الصورة المدعومة.
- تضبط الإعدادات اللغة والمدينة وطريقة حساب الصلاة والمظهر. يعيد زر «الترتيب الآن» حساب المواضع. يرصد الترتيب التلقائي تغييرات الشاشتين الأوليين ما دامت قائمة الشريط تعمل. أوقفه للحفاظ على المواضع اليدوية.
- اختر ملف WAV للأذان أو فعّل التنبيهات. تحتاج التنبيهات المرئية إلى شريط النظام وإذن ويندوز. يوقف وضع الألعاب ووضع توفير البطارية تحليل الخلفية وتدويرها، ويستخدمان البيانات الاختيارية المخزّنة مع استمرار الساعة والصلاة والطقس.
- يدعم تبويب سطح المكتب مجلّد صور JPEG أو PNG أو BMP. يتطلب التدوير نسخة احتياطية مدعومة. يحافظ المثبّت على عروض الشرائح وSpotlight والخلفيات التي لا يستطيع استعادتها بأمان، ويحفظ الصورة المشتركة العادية قبل تغييرها.
- يستورد تبويب الأدوات التفضيلات ويصدّرها بصيغة JSON، بما فيها مسارات الملفات المحلية. راجع الاستيراد قبل الحفظ. لا يتضمّن التصدير المدينة أو مواضع الأدوات أو ذاكرة التخزين المؤقت أو نسخ الخلفية. يبحث زر «التحقّق من التحديثات» عند الطلب فقط.
- فعّل الأدوات الاختيارية من **Rainmeter → Manage → Skins → QabatiyaHUD → CustomWidgets**. اضبط <code dir="ltr">VerseMode</code> و<code dir="ltr">MatchTeams</code> في <code dir="ltr">@Resources/Variables.inc</code> مع الحفاظ على ترميز UTF-16 LE مع BOM. افصل أسماء الفرق أو معرّفاتها بالرمز <code>|</code>.

## خيارات الأوامر

يقبل <code dir="ltr">Restore-Windows.cmd</code> الخيارات <code dir="ltr">-Language ar</code> و<code dir="ltr">-Language en</code> و<code dir="ltr">-NoStartup</code> و<code dir="ltr">-KeepWallpaper</code> و<code dir="ltr">-Offline</code> و<code dir="ltr">-InstallSkill</code> و<code dir="ltr">-DependencyDirectory</code>. استخدم <code dir="ltr">-ResetLayout</code> لإعادة ضبط المواضع فقط. يعرض <code dir="ltr">Diagnose-Windows.cmd -Text</code> تقريراً نصياً.

## الإزالة والاسترداد

شغّل <code dir="ltr">Uninstall-Windows.cmd</code> من المجلّد المستخرج. يزيل الأدوات التي يديرها المثبّت ويحاول إعادة الإعدادات السابقة. تبقى البرامج المشتركة والصور المحمّلة والملفات غير المرتبطة والتعديلات اللاحقة. تجد التقارير والنسخ الاحتياطية في <code dir="ltr">%LOCALAPPDATA%\QabatiyaHUD</code>. عند انقطاع التثبيت يحاول المثبّت أو برنامج الإزالة الاسترداد في التشغيل التالي. أزل التثبيت اليدوي يدوياً.

## استكشاف الأخطاء

- إذا توقّف الإعداد، راجع السجل واحتفظ بالمجلّد المستخرج ثم أعد المحاولة.
- إذا اختفت أداة خارج الشاشة، أعد الترتيب بعد تغيير عدد الشاشات أو دقّتها. استخدم Monitor1 لشاشة واحدة.
- إذا لم تتغيّر الخلفية العادية، أوقف مؤقتاً برامج الخلفية الأخرى. يحافظ المثبّت على عروض الشرائح وSpotlight.
- إذا اختلفت المواقيت أو غابت بيانات الطقس والمباريات، راجع المدينة وطريقة الحساب والاتصال. قد تختلف المواقيت التقديرية عن التقويم المحلي، وقد تكون تغطية المصادر ناقصة.
- إذا غابت الضبابية، تحقّق من Rainmeter بنواة ٦٤ بت وإضافة FrostBehind وتأثيرات الشفافية في ويندوز.

<a href="../SECURITY.md">الأمان</a> · <a href="../RELEASE.md">ملاحظات الإصدار</a> · <a href="../FINAL_REPORT.md">تقرير الاختبارات</a>

</div>
