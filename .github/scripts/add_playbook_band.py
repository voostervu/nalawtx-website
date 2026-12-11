#!/usr/bin/env python3
"""Add the Crash Playbook download band to blog posts that do not have it.

Usage:  python .github/scripts/add_playbook_band.py            (every blog post, all languages)
        python .github/scripts/add_playbook_band.py <slug>     (one post, all languages)

The band goes right above the footer, in the page's own language, with a direct
link to the PDF and a smaller link to the newsletter signup. Safe to run again.
"""
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CC = {"en": "fsVlJef", "es": "CdVkknh", "vi": "ivyYaB6"}
PDF = {"en": "houston-crash-playbook.pdf", "es": "houston-crash-playbook-es.pdf", "vi": "houston-crash-playbook-vi.pdf"}
TEXT = {
    "en": ("FREE DOWNLOAD", "The Houston Crash Playbook",
           "A 15-page guide to the first 7 days after a Texas car accident: what to do, what to avoid, who pays the bills, and a worksheet to fill in at the scene. No email needed.",
           "Download the free Playbook (PDF)",
           'Also in <a href="{es}" target="_blank" rel="noopener">Espa&ntilde;ol</a> and <a href="{vi}" target="_blank" rel="noopener">Ti&#7871;ng Vi&#7879;t</a>.',
           'Want one useful tip a month from Vu Nguyen? <a href="{cc}" rel="noopener">Join the free newsletter</a>.'),
    "es": ("DESCARGA GRATIS", "Manual de Choques de Houston",
           "Una gu&iacute;a de 15 p&aacute;ginas sobre los primeros 7 d&iacute;as despu&eacute;s de un choque en Texas: qu&eacute; hacer, qu&eacute; evitar, qui&eacute;n paga las cuentas y una hoja para llenar en el lugar del choque. No necesita dar su correo.",
           "Descargar el Manual gratis (PDF)",
           'Tambi&eacute;n en <a href="{en}" target="_blank" rel="noopener">English</a> y <a href="{vi}" target="_blank" rel="noopener">Ti&#7871;ng Vi&#7879;t</a>.',
           '&iquest;Quiere un consejo &uacute;til al mes? <a href="{cc}" rel="noopener">Suscr&iacute;base al bolet&iacute;n gratis</a> (en ingl&eacute;s).'),
    "vi": ("TẢI XUỐNG MIỄN PHÍ", "Sổ tay Tai nạn Houston",
           "Hướng dẫn 15 trang về 7 ngày đầu sau tai nạn xe tại Texas: nên làm gì, nên tránh gì, ai trả hóa đơn, và một phiếu ghi để điền tại hiện trường. Không cần nhập email.",
           "Tải Sổ tay miễn phí (PDF)",
           'Cũng có bằng <a href="{en}" target="_blank" rel="noopener">English</a> và <a href="{es}" target="_blank" rel="noopener">Espa&ntilde;ol</a>.',
           'Muốn nhận một mẹo hữu ích mỗi tháng? <a href="{cc}" rel="noopener">Đăng ký bản tin miễn phí</a> (bằng tiếng Anh).'),
}
FOOTER = '<footer class="ftr"'


def band(lang, up):
    eye, head, body, btn, also, nl = TEXT[lang]
    links = {k: f"{up}assets/{v}" for k, v in PDF.items()}
    links["cc"] = f"https://lp.constantcontactpages.com/sl/{CC[lang]}"
    return f'''<section class="nl-band" id="playbook" style="background:#f5f7fb;border-top:1px solid #dfe4ec;padding:2.75rem 0;text-align:center;">
  <div class="wrap">
    <p style="margin:0 0 0.4rem 0;font-size:0.78rem;letter-spacing:0.14em;font-weight:700;color:#a8802a;">{eye}</p>
    <h2 style="margin:0 0 0.6rem 0;font-size:1.6rem;">{head}</h2>
    <p style="margin:0 auto 1.25rem auto;max-width:56ch;opacity:0.85;">{body}</p>
    <a href="{links[lang]}" class="btn btn--primary" target="_blank" rel="noopener">{btn}</a>
    <p style="margin:0.9rem 0 0 0;font-size:0.88rem;opacity:0.8;">{also.format(**links)}</p>
    <p style="margin:0.5rem 0 0 0;font-size:0.88rem;opacity:0.8;">{nl.format(**links)}</p>
  </div>
</section>

'''


def main():
    slug = sys.argv[1] if len(sys.argv) > 1 else "*"
    added = 0
    for lang, folder in (("en", "blog"), ("es", "es/blog"), ("vi", "vi/blog")):
        for path in sorted(glob.glob(os.path.join(ROOT, folder, f"{slug}.html"))):
            if os.path.basename(path) == "index.html" and lang != "en":
                continue
            text = open(path, encoding="utf-8").read()
            if 'class="nl-band"' in text or text.count(FOOTER) != 1:
                continue
            up = "../" * folder.count("/") + "../"
            open(path, "w", encoding="utf-8").write(text.replace(FOOTER, band(lang, up) + FOOTER))
            added += 1
            print("added:", os.path.relpath(path, ROOT))
    print(f"{added} page(s) updated")


if __name__ == "__main__":
    main()
