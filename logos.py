import html
INK,PAPER,AMB,BLUE="#0f1720","#ffffff","#e0a030","#5b9bf0"
L=f'fill="none" stroke="{PAPER}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"'
A=L.replace(PAPER,AMB)
W=[("noam","Noam","נועם","CEO","מנכ״ל","שום דבר לא נכנס בלי סיבה",f'<circle cx="32" cy="32" r="17" {L}/><path d="M39 25 L29 29 L25 39 L35 35 Z" {A}/><path d="M32 11v4M32 49v4M11 32h4M49 32h4" {L}/>'),
("tal","Tal","טל","Senior builder","בנייה בכירה","מספר שאפשר לסמוך עליו",f'<path d="M32 12 C40 23 46 30 46 38 a14 14 0 0 1 -28 0 C18 30 24 23 32 12 Z" {L}/><path d="M21 38 h6 l3 -7 l4 13 l3 -6 h6" {A}/>'),
("shaked","Shaked","שקד","Builder","בנייה","מסך שמבינים במבט אחד",f'<path d="M32 11 C45 22 47 37 32 53 C17 37 19 22 32 11 Z" {L}/><path d="M32 20 v24 M26.5 26 v13 M37.5 26 v13" {A}/>'),
("adi","Adi","עדי","Senior reviewer","ביקורת בכירה","אם זה נשבר, זה נשבר כאן קודם",f'<path d="M21 15 h22 l9 12 l-20 24 l-20 -24 Z" {L}/><path d="M12 27 h40 M32 51 l-8 -24 l4 -12 M32 51 l8 -24 l-4 -12" {A}/>'),
("gal","Gal","גל","Reviewer","ביקורת","עיניים טריות, בכל פעם",f'<path d="M10 36 c5 -12 11 -12 16 0 s11 12 16 0 s8 -11 12 -6" {L}/><path d="M10 46 c5 -8 11 -8 16 0 s11 8 16 0 s8 -7 12 -4" {A}/><circle cx="32" cy="18" r="4.5" {A}/>'),
("yuval","Yuval","יובל","Explorer","חיפוש","מוצאים, לא מנחשים",f'<path d="M32 53 V36 C32 28 20 27 18 13 M32 36 C32 27 45 28 46 13" {L}/><path d="M32 36 V13" {A}/><circle cx="32" cy="13" r="2.4" fill="{AMB}"/>'),
("rotem","Rotem","רותם","Architect","אדריכלות","החלטה אחת, עם הראיות",f'<path d="M14 51 V33 a18 18 0 0 1 36 0 V51 M10 51 h44" {L}/><path d="M24 51 V35 a8 8 0 0 1 16 0 V51 M32 15 v6" {A}/>'),
("or","Or","אור","Vision adviser","ייעוץ חזון","מה שאנשים באמת רואים",f'<path d="M20 43 a12 12 0 0 1 24 0 M10 43 h44 M16 51 h32" {L}/><path d="M32 13 v9 M14 22 l6 6 M50 22 l-6 6" {A}/>')]
def tile(x=0,y=0,s=64,art=""): return f'<g transform="translate({x} {y}) scale({s/64})"><rect x="1" y="1" width="62" height="62" rx="15" fill="{INK}"/>{art}</g>'
for k,en,he,r,rh,c,art in W:
    open(f"docs/dev/company/{k}.svg","w",encoding="utf8").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="{en} - {r}">{tile(art=art)}</svg>\n')
o=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 640" role="img" aria-label="The Signal Viewer company" font-family="IBM Plex Sans Hebrew, Heebo, Arial, sans-serif">','<rect width="1120" height="640" fill="#eef1f5"/>',
 f'<text x="1080" y="58" direction="rtl" text-anchor="start" font-size="30" font-weight="700" fill="{INK}">החברה של Signal Viewer</text>','<text x="1080" y="88" direction="rtl" text-anchor="start" font-size="16" fill="#54606e">מהקובץ אל הסיבה, ועד להוכחה שהיא נעלמה</text>']
for i,(k,en,he,r,rh,c,art) in enumerate(W):
    x=40+(3-i%4)*265; y=120+(i//4)*250
    o+= [f'<rect x="{x}" y="{y}" width="245" height="226" rx="14" fill="#fff" stroke="#d6dce4"/>',tile(x+82,y+22,82,art),
     f'<text x="{x+122}" y="{y+138}" text-anchor="middle" font-size="22" font-weight="700" fill="{INK}">{he}</text>',
     f'<text x="{x+122}" y="{y+162}" text-anchor="middle" font-size="14" fill="#54606e">{rh}</text>',
     f'<text x="{x+122}" y="{y+198}" text-anchor="middle" font-size="14.5" font-weight="600" fill="#8a5a00">{html.escape(c)}</text>']
o+=['</svg>']; open("docs/dev/company/team.svg","w",encoding="utf8").write("\n".join(o)+"\n")
