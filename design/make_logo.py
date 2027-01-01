import math, sys
out = sys.argv[1]
C = 256
def pt(r, deg):  # 0 deg = top, clockwise
    a = math.radians(deg - 90)
    return C + r*math.cos(a), C + r*math.sin(a)
def seg(r1, r2, d1, d2):
    x1,y1 = pt(r2,d1); x2,y2 = pt(r2,d2); x3,y3 = pt(r1,d2); x4,y4 = pt(r1,d1)
    return (f"M{x1:.1f},{y1:.1f} A{r2},{r2} 0 0 1 {x2:.1f},{y2:.1f} "
            f"L{x3:.1f},{y3:.1f} A{r1},{r1} 0 0 0 {x4:.1f},{y4:.1f} Z")
BLACK, CREAM, RED, GREEN = "#141414", "#F1E4C3", "#B3202A", "#17703C"
rim = []
for i in range(20):
    d1, d2 = -9 + 18*i, 9 + 18*i
    rim.append(f'<path d="{seg(200, 224, d1, d2)}" fill="{RED if i % 2 == 0 else GREEN}"/>')
    rim.append(f'<path d="{seg(176, 200, d1, d2)}" fill="{"#1f1f1f" if i % 2 == 0 else "#E7D7B0"}"/>')
faint = "".join(
    f'<line x1="{pt(40,-9+18*i)[0]:.1f}" y1="{pt(40,-9+18*i)[1]:.1f}" '
    f'x2="{pt(176,-9+18*i)[0]:.1f}" y2="{pt(176,-9+18*i)[1]:.1f}" stroke="#E2D1A8" stroke-width="2"/>'
    for i in range(20))
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
<defs>
  <linearGradient id="barrel" x1="0" y1="-1" x2="0" y2="1" gradientUnits="objectBoundingBox">
    <stop offset="0" stop-color="#FAFAFA"/><stop offset="0.45" stop-color="#B9C0C6"/>
    <stop offset="1" stop-color="#5A6168"/></linearGradient>
  <linearGradient id="steel" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#F2F4F6"/><stop offset="1" stop-color="#7C848C"/></linearGradient>
  <linearGradient id="beanie" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#4A4F55"/><stop offset="1" stop-color="#2F3338"/></linearGradient>
  <clipPath id="inner"><circle cx="256" cy="256" r="176"/></clipPath>
</defs>
<!-- odznaka: obrys, pierścień double + pola tarczy -->
<circle cx="256" cy="256" r="236" fill="{BLACK}"/>
{''.join(rim)}
<circle cx="256" cy="256" r="176" fill="{CREAM}"/>
<g clip-path="url(#inner)">{faint}
  <circle cx="256" cy="256" r="110" fill="none" stroke="#E2D1A8" stroke-width="2"/>
</g>
<circle cx="256" cy="256" r="176" fill="none" stroke="{BLACK}" stroke-width="6"/>
<circle cx="256" cy="256" r="224" fill="none" stroke="{BLACK}" stroke-width="5"/>

<!-- krasnal: tułów (przycięty do środka odznaki) -->
<g clip-path="url(#inner)">
  <path d="M120,460 C128,392 170,360 214,352 L298,352 C342,360 384,392 392,460 Z"
        fill="#1C1C1C" stroke="{BLACK}" stroke-width="6" stroke-linejoin="round"/>
  <path d="M330,372 C356,386 374,410 382,460 L344,460 C340,420 330,396 314,380 Z" fill="#333333"/>
  <path d="M236,354 L256,392 L276,354" fill="none" stroke="#5A5A5A" stroke-width="4"/>
</g>

<!-- uszy -->
<path d="M196,236 L150,204 L170,250 C176,262 188,266 198,262 Z" fill="#E9B48C" stroke="{BLACK}" stroke-width="6" stroke-linejoin="round"/>
<path d="M316,236 L362,204 L342,250 C336,262 324,266 314,262 Z" fill="#E9B48C" stroke="{BLACK}" stroke-width="6" stroke-linejoin="round"/>
<path d="M186,236 L162,218 L176,250 Z" fill="#D39A72"/>
<path d="M326,236 L350,218 L336,250 Z" fill="#D39A72"/>

<!-- twarz -->
<ellipse cx="256" cy="246" rx="62" ry="66" fill="#E9B48C" stroke="{BLACK}" stroke-width="6"/>

<!-- broda: długa, falista, ze szpicem (jak ikonka krasnala w fit) -->
<path d="M194,250 C190,296 204,344 232,372 C240,380 248,388 256,398 C264,388 272,380 280,372
         C308,344 322,296 318,250 C306,276 290,288 256,290 C222,288 206,276 194,250 Z"
      fill="#7A4B2B" stroke="{BLACK}" stroke-width="6" stroke-linejoin="round"/>
<path d="M226,300 C230,324 238,346 250,366 M286,300 C282,324 274,346 262,366
         M210,290 C214,312 222,332 232,348 M302,290 C298,312 290,332 280,348
         M256,300 C254,326 256,350 256,380"
      fill="none" stroke="#4E2F1A" stroke-width="3" stroke-linecap="round"/>
<!-- bokobrody przy uszach -->
<path d="M196,228 C186,240 186,258 196,268 M316,228 C326,240 326,258 316,268"
      fill="none" stroke="#7A4B2B" stroke-width="10" stroke-linecap="round"/>

<!-- oczy i brwi: surowe spojrzenie prosto w oglądającego, krzaczaste brwi w „V" -->
<ellipse cx="234" cy="240" rx="10" ry="8" fill="#FFFFFF" stroke="{BLACK}" stroke-width="3"/>
<ellipse cx="278" cy="240" rx="10" ry="8" fill="#FFFFFF" stroke="{BLACK}" stroke-width="3"/>
<circle cx="234" cy="241" r="5" fill="{BLACK}"/><circle cx="278" cy="241" r="5" fill="{BLACK}"/>
<circle cx="236" cy="239" r="1.6" fill="#FFFFFF"/><circle cx="280" cy="239" r="1.6" fill="#FFFFFF"/>
<path d="M222,240 C226,231 242,231 246,240 L247,229 L221,229 Z" fill="#E9B48C"/>
<path d="M266,240 C270,231 286,231 290,240 L291,229 L265,229 Z" fill="#E9B48C"/>
<path d="M223,239 C228,234 240,234 245,239 M267,239 C272,234 284,234 289,239" fill="none" stroke="{BLACK}" stroke-width="3.5" stroke-linecap="round"/>
<path d="M208,216 C220,214 236,220 250,232 C238,228 224,226 212,228 Z" fill="#5A3820" stroke="{BLACK}" stroke-width="3" stroke-linejoin="round"/>
<path d="M304,216 C292,214 276,220 262,232 C274,228 288,226 300,228 Z" fill="#5A3820" stroke="{BLACK}" stroke-width="3" stroke-linejoin="round"/>
<path d="M256,226 v10" stroke="#C98D66" stroke-width="3" stroke-linecap="round"/>

<!-- nos -->
<ellipse cx="256" cy="262" rx="15" ry="13" fill="#E0A07A" stroke="{BLACK}" stroke-width="4"/>
<ellipse cx="251" cy="257" rx="4" ry="3" fill="#F3C9A8"/>

<!-- wąsy (podkręcone) -->
<path d="M256,276 C240,268 222,270 210,280 C200,288 194,282 196,272 C190,286 200,298 214,294
         C230,290 244,286 256,284 C268,286 282,290 298,294 C312,298 322,286 316,272
         C318,282 312,288 302,280 C290,270 272,268 256,276 Z"
      fill="#6B4226" stroke="{BLACK}" stroke-width="5" stroke-linejoin="round"/>

<!-- czapka krasnala: wysoka i szpiczasta, czubek opada w prawo, pompon, jasny otok (jak ikonka w fit) -->
<path d="M190,208 C186,160 206,112 244,80 C268,60 298,46 326,52 C350,58 368,80 376,110
         C380,126 382,142 380,158 C372,140 360,124 346,114 C336,108 330,106 326,106
         C330,140 330,176 326,208 Z"
      fill="#17703C" stroke="{BLACK}" stroke-width="6" stroke-linejoin="round"/>
<path d="M326,56 C350,62 366,84 374,112 C366,100 354,92 340,88 C336,74 332,64 326,56 Z" fill="#0F5229"/>
<path d="M214,194 C212,156 226,118 256,90" fill="none" stroke="#3FA66A" stroke-width="6" stroke-linecap="round"/>
<circle cx="380" cy="170" r="16" fill="{CREAM}" stroke="{BLACK}" stroke-width="5"/>
<path d="M372,164 l5,4 M382,160 l2,6 M386,172 l-5,2 M374,176 l4,-3" stroke="#C9B98F" stroke-width="2.5" stroke-linecap="round"/>
<rect x="182" y="196" width="148" height="30" rx="14" fill="{CREAM}" stroke="{BLACK}" stroke-width="6"/>
<path d="M196,204 q6,8 0,14 M214,204 q6,8 0,14 M232,204 q6,8 0,14 M250,204 q6,8 0,14 M268,204 q6,8 0,14 M286,204 q6,8 0,14 M304,204 q6,8 0,14 M320,204 q4,8 0,14"
      fill="none" stroke="#C9B98F" stroke-width="2.5" stroke-linecap="round"/>

<!-- lotka: duża, na pierwszym planie, po przekątnej, wychodzi poza odznakę -->
<g transform="translate(262,352) rotate(-32)">
  <!-- jasna obwódka, żeby odcięła się od tła -->
  <g stroke="{CREAM}" stroke-width="20" stroke-linejoin="round" fill="{CREAM}">
    <path d="M-112,0 L-152,-48 L-206,-52 L-188,0 L-206,52 L-152,48 Z"/>
    <rect x="-124" y="-8" width="92" height="16" rx="4"/>
    <path d="M-40,-17 C-10,-24 50,-24 86,-12 L86,12 C50,24 -10,24 -40,17 Z"/>
    <path d="M84,-7 L206,0 L84,7 Z"/>
  </g>
  <!-- piórko -->
  <path d="M-112,0 L-152,-48 L-206,-52 L-188,0 L-206,52 L-152,48 Z"
        fill="#C8102E" stroke="{BLACK}" stroke-width="6" stroke-linejoin="round"/>
  <path d="M-128,0 L-156,-34 L-180,-36 L-170,0 L-180,36 L-156,34 Z" fill="#E5484D"/>
  <path d="M-206,0 L-112,0" stroke="{BLACK}" stroke-width="4"/>
  <!-- shaft -->
  <rect x="-124" y="-8" width="92" height="16" rx="4" fill="#222" stroke="{BLACK}" stroke-width="5"/>
  <rect x="-118" y="-5" width="80" height="4" rx="2" fill="#555"/>
  <!-- beczka (wolfram) z radełkiem -->
  <path d="M-40,-17 C-10,-24 50,-24 86,-12 L86,12 C50,24 -10,24 -40,17 Z"
        fill="url(#barrel)" stroke="{BLACK}" stroke-width="6" stroke-linejoin="round"/>
  <path d="M-24,-18 v36 M-14,-19 v38 M-4,-20 v40 M34,-20 v40 M44,-19 v38 M54,-18 v36"
        stroke="#4A5158" stroke-width="3"/>
  <path d="M8,-20 v40 M22,-20 v40" stroke="{BLACK}" stroke-width="4"/>
  <!-- grot -->
  <path d="M84,-7 L206,0 L84,7 Z" fill="url(#steel)" stroke="{BLACK}" stroke-width="5" stroke-linejoin="round"/>
  <path d="M90,-3 L180,-0.5" stroke="#FFFFFF" stroke-width="2"/>
</g>
<!-- błysk przy grocie -->
<path d="M458,214 l5,-13 l5,13 l13,5 l-13,5 l-5,13 l-5,-13 l-13,-5 Z" fill="{CREAM}" stroke="{BLACK}" stroke-width="4" stroke-linejoin="round"/>
</svg>'''
open(out, "w").write(svg)
