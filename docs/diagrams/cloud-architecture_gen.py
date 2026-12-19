import html
W,H=1500,1130
o=[]
def a(s): o.append(s)
def t(x,y,s,size=15,w='500',fill='#111827',anchor='middle',extra=''):
    a(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{w}" fill="{fill}" text-anchor="{anchor}" {extra}>{html.escape(s)}</text>')
def label(cx,y,l1,l2=None):
    t(cx,y,l1,15.5,'700'); 
    if l2: t(cx,y+19,l2,13,'500','#475569')
def tile(cx,cy,c1,c2,glyph):
    x,y=cx-32,cy-32
    a(f'<rect x="{x}" y="{y}" width="64" height="64" rx="15" fill="url(#g_{c1[1:]})" filter="url(#sh)"/>')
    a(f'<g transform="translate({cx},{cy})" fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round">{glyph}</g>')
GL={
 'user':'<circle cx="0" cy="-8" r="9"/><path d="M-17,19 a17,15 0 0 1 34,0"/>',
 'cloud':'<path d="M-18,12 h30 a10,10 0 0 0 0,-20 a14,14 0 0 0 -27,-3 a11,11 0 0 0 -3,23 z" fill="#fff" stroke="none"/>',
 'container':'<rect x="-16" y="-14" width="32" height="28" rx="2"/><rect x="-7" y="-6" width="14" height="12" fill="#fff" stroke="none"/><path d="M-22,-8 h6 M-22,0 h6 M-22,8 h6 M16,-8 h6 M16,0 h6 M16,8 h6"/>',
 'db':'<ellipse cx="0" cy="-13" rx="16" ry="6"/><path d="M-16,-13 v26 a16,6 0 0 0 32,0 v-26"/><path d="M-16,0 a16,6 0 0 0 32,0"/>',
 'redis':'<path d="M0,-18 l18,8 l-18,8 l-18,-8 z"/><path d="M-18,0 l18,8 l18,-8"/><path d="M-18,10 l18,8 l18,-8"/>',
 'kafka':'<circle cx="-14" cy="0" r="6" fill="#fff" stroke="none"/><circle cx="12" cy="-14" r="5" fill="#fff" stroke="none"/><circle cx="12" cy="14" r="5" fill="#fff" stroke="none"/><path d="M-9,-2 L8,-12 M-9,3 L8,12"/>',
 'lock':'<rect x="-14" y="-3" width="28" height="22" rx="4"/><path d="M-8,-3 v-6 a8,8 0 0 1 16,0 v6"/><circle cx="0" cy="8" r="2.5" fill="#fff" stroke="none"/>',
 'registry':'<path d="M0,-19 l17,10 v20 l-17,10 l-17,-10 v-20 z"/><path d="M0,-19 v20 M-17,-9 l17,10 l17,-10"/>',
 'git':'<circle cx="-12" cy="-12" r="5"/><circle cx="-12" cy="14" r="5"/><circle cx="12" cy="-2" r="5"/><path d="M-12,-7 v16 M-12,-2 q0,-0 12,-0"/>',
 'flame':'<path d="M0,-20 c4,10 14,12 14,24 a14,14 0 0 1 -28,0 c0,-8 6,-10 6,-18 c3,3 4,5 4,8 c2,-4 4,-8 4,-14 z" fill="#fff" stroke="none"/>',
 'bars':'<path d="M-15,16 v-12 M-5,16 v-24 M5,16 v-16 M15,16 v-30"/>',
 'tempo':'<circle cx="0" cy="0" r="16"/><path d="M0,-8 v8 l7,5"/>',
 'loki':'<path d="M-14,-14 h28 M-14,-5 h20 M-14,4 h28 M-14,13 h14"/>',
}
COL={'violet':('#7c3aed','#a78bfa'),'orange':('#ea580c','#fb923c'),'blue':('#2563eb','#60a5fa'),'green':('#16a34a','#4ade80'),'red':('#dc2626','#f87171'),'dark':('#1f2937','#4b5563'),'yellow':('#ca8a04','#facc15'),'teal':('#0d9488','#2dd4bf'),'pink':('#db2777','#f472b6'),'grey':('#64748b','#94a3b8')}
def icon(cx,cy,color,glyph,l1,l2=None):
    c1,c2=COL[color]; tile(cx,cy,c1,c2,GL[glyph]); label(cx,cy+56,l1,l2)
def icon_side(cx,cy,color,glyph,l1,l2=None):
    c1,c2=COL[color]; tile(cx,cy,c1,c2,GL[glyph]); t(cx+46,cy-2,l1,15.5,'700','#111827','start')
    if l2: t(cx+46,cy+18,l2,13,'500','#475569','start')
def line(pts,dash='6 5',color='#111827',marker=True,sw=1.8):
    p=' '.join(f'{x},{y}' for x,y in pts); m=' marker-end="url(#ar)"' if marker else ''
    a(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-dasharray="{dash}"{m} stroke-linejoin="round"/>')
def tag(x,y,s,w=None,color='#111827'):
    w=w or len(s)*7.2+14; a(f'<rect x="{x-w/2}" y="{y-12}" width="{w}" height="20" fill="#fff"/>'); t(x,y+3,s,13,'600',color)
def region(x,y,w,h,title,color,dash='7 6',fill='none',sw=1.8,icon_col=None):
    a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fill}" stroke="{color}" stroke-width="{sw}" stroke-dasharray="{dash}"/>')
    a(f'<rect x="{x+14}" y="{y-13}" width="{len(title)*8.2+30}" height="26" fill="#fff"/>')
    a(f'<rect x="{x+18}" y="{y-9}" width="18" height="18" rx="4" fill="{color}"/>'); t(x+44,y+5,title,15.5,'800','#111827','start')

a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica Neue, Helvetica, Arial, sans-serif">')
defs='<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#111827"/></marker><filter id="sh" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-opacity="0.18"/></filter>'
for k,(c1,c2) in COL.items(): defs+=f'<linearGradient id="g_{c1[1:]}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c2}"/><stop offset="1" stop-color="{c1}"/></linearGradient>'
a(defs+'</defs>')
a(f'<rect width="{W}" height="{H}" fill="#e6e0f5"/>')
a(f'<rect x="28" y="28" width="{W-56}" height="{H-56}" rx="26" fill="#ffffff"/>')

# ---- top
icon(150,100,'violet','user','Browser','web UI and short links')
icon_side(700,100,'orange','cloud','Cloudflare DNS','records set to DNS only')
line([(190,100),(660,100)]); tag(425,92,'1  resolve app. api. go.',150)

# ---- Google Cloud region
region(60,215,870,490,'Google Cloud  ·  asia-southeast1','#2563eb')
region(90,262,810,230,'Cloud Run  ·  scales 0 to 2 instances','#16a34a','0',fill='#f3fbf5',sw=2.2)
icon(230,360,'blue','container','Web UI','app.  React')
icon(490,360,'blue','container','link-service','api.  :8081')
icon(750,360,'red','container','redirect-service','go.  :8082  hot path')
line([(680,134),(680,185),(230,185),(230,324)]); tag(330,185,'app.',44)
line([(700,134),(700,160),(490,160),(490,324)]); tag(590,160,'api.',44)
line([(722,134),(722,324)]); tag(722,290,'go.',36)
line([(264,360),(456,360)]); tag(360,352,'API calls',64)
# bottom row in region
icon(300,590,'red','lock','Secret Manager','keys and passwords')
icon(600,590,'orange','registry','Artifact Registry','one image per commit')
line([(300,550),(300,492)]); tag(300,521,'secrets at start',104)
line([(600,550),(600,492)]); tag(600,521,'image pull',70)
# github
icon(790,850,'dark','git','GitHub Actions','test, build, push, deploy')
line([(790,810),(790,745),(600,745),(600,705)]); tag(695,745,'Workload Identity Federation, no stored keys',300)

# ---- observability (local)
region(60,735,430,350,'Local monitoring','#7c3aed')
icon(160,850,'orange','flame','Prometheus','scrape every 5 s')
icon(390,850,'orange','bars','Grafana','26-panel dashboard')
line([(196,850),(354,850)]); tag(275,842,'queries',54)
icon(160,985,'grey','loki','Loki','logs (next)'); icon(390,985,'grey','tempo','Tempo','traces (next)')

# ---- managed data
region(990,215,440,305,'Managed data  ·  Singapore','#16a34a')
icon_side(1050,300,'green','db','Neon PostgreSQL','users and links')
icon_side(1050,430,'pink','redis','Upstash Redis','cache and rate limits')
line([(784,372),(1010,372),(1010,430),(1016,430)]); tag(900,364,'cache lookup, 500 ms',140)
line([(784,346),(1000,346),(1000,300),(1016,300)]); tag(880,338,'on a miss, read-only',130)
line([(490,324),(490,236),(1050,236),(1050,264)]); tag(760,236,'create, list, delete',130)

# ---- event pipeline
region(990,570,440,515,'Event pipeline  ·  runs locally today','#ca8a04')
icon(1100,690,'yellow','kafka','Kafka','topic clicks, 3 partitions')
icon(1330,690,'green','container','analytics-service',':8083  consumer + stats')
icon(1330,930,'green','db','PostgreSQL','clicks table')
line([(1135,690),(1294,690)]); tag(1215,682,'consume',60)
line([(1330,780),(1330,892)]); tag(1330,836,'insert, ignore duplicates',156)
line([(750,452),(750,470),(955,470),(955,690),(1064,690)]); tag(955,600,'click event, may drop',138)
line([(470,452),(470,545),(1330,545),(1330,652)]); tag(900,545,'owner stats request, internal key',210)
t(60,1112,'Dotted arrows are calls over the network. Icons are generic, not vendor logos.',12.5,'500','#64748b','start')
a('</svg>')
open('cloud.svg','w').write('\n'.join(o)); open('cloud.html','w').write('<html><body style="margin:0">'+'\n'.join(o)+'</body></html>')
