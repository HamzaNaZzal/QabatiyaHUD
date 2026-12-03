# Contributing · المساهمة

English and Arabic issues and pull requests are welcome. Describe the affected skin, display count, Windows build, and what you verified. Keep unrelated changes out of the patch.

- Run `python -B -m unittest discover -s tests -v` and `powershell.exe -NoProfile -File tests/test_setup.ps1`.
- Keep Rainmeter INI, INC and Lua files UTF-16 LE with BOM. Preserve the RTL Arabic layout and shared Liquid Glass styles.
- Test installation and removal in a disposable Sandbox with a read-only package mapping and a separate results folder.

نرحّب بالبلاغات وطلبات المراجعة بالعربية والإنجليزية. اذكر الواجهة المتأثرة وإصدار ويندوز وعدد الشاشات وكيف اختبرت التغيير. اختبر التثبيت والإزالة في بيئة معزولة واحتفظ بترميز UTF-16 LE لملفات Rainmeter.

## Privacy checks before publishing

The privacy check reports entry numbers and categories without echoing matches
or file paths. CI runs generic checks with no access to your local terms. It handles UTF-8 and UTF-16 source, common screenshot metadata and
ZIP contents. GitHub Actions checks the tracked source snapshot and checks the
Windows package ZIP before uploading it. Review screenshot pixels separately
for visible names, notifications or other personal details.

Stage intended files and check the exact Git index before committing. For private
project names and URLs, put one literal per line in an owner-only file outside
the clone, or use an owner-only `.privacy-terms` file excluded locally in
`.git/info/exclude`. Supply its path only to the local check. Review archived
images and release files before publication.

```sh
python3 -B scripts/check_privacy.py --staged --terms-file "$QABATIYA_PRIVACY_TERMS"
```

For a standalone image or ZIP, use `--file`. Keep audit results and private term
lists outside the repository. Set the clone-local `user.email` to the noreply address from your GitHub email
settings. Verify the effective author and committer with `git var GIT_AUTHOR_IDENT`
and `git var GIT_COMMITTER_IDENT` before you publish.

## Develop on Zorin OS

See [the Linux guide](https://github.com/HamzaNazzal/QabatiyaHUD/blob/zorin-development/linux/README.md) and
[the Arabic guide](https://github.com/HamzaNazzal/QabatiyaHUD/blob/zorin-development/linux/README.ar.md)
for dependencies, native testing, packaging and desktop-specific controls.
Windows Rainmeter integration continues to use its own workflow.
