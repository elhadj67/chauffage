import cadquery as cq,os,csv,json,zipfile,math
from pathlib import Path
P=str(Path(__file__).resolve().parent / 'v6_bureau_etudes');os.makedirs(P,exist_ok=True)
A=cq.Assembly(name='COFFRET_380_280_160_REV6_COFFRET_INTEGRE'); inventory=[]; parts=[]
C={'shell':(0.77,.79,.81),'panel':(.83,.85,.87),'black':(.11,.13,.16),'pcb':(.06,.37,.22),'metal':(.68,.68,.68),'clear':(.65,.76,.80),'seal':(.08,.09,.10),'lv':(.08,.50,.40),'hv':(.12,.30,.56)}
def B(w,h,d,x,y,z):return cq.Workplane('XY').box(w,h,d).translate((x,y,z))
def cyl(r,h,x,y,z):return cq.Workplane('XY').circle(r).extrude(h).translate((x,y,z))
def alongy(r,length,x,y,z):return cq.Workplane().newObject([cq.Solid.makeCylinder(r,length,cq.Vector(x,y,z),cq.Vector(0,1,0))])
def add(code,label,wp,mat,kind='Enveloppe',qty=1,notes=''):
 try: solid=wp.val() if isinstance(wp,cq.Workplane) else wp
 except Exception as e: raise RuntimeError((label,e))
 A.add(solid,name=code+'_'+label,color=cq.Color(*C.get(mat,C['shell'])))
 parts.append((code,label,solid));inventory.append([code,label,kind,qty,mat,notes])
# BASE enclosure: back z=0..6, 6 mm walls to z=134; rounded corners in x-y
base=B(380,280,134,0,0,67).edges('|Z').fillet(12).cut(B(374,274,131,0,0,68.5).edges('|Z').fillet(9))
# 2-row cable entry holes precisely in underside y=-140
entry=[]
for j,z in enumerate([44,91]):
 for i,x in enumerate([-161,-120,-79,-38]):entry.append(('M20',j*4+i+1,x,z,10.5,12.5))
for j,(x,z) in enumerate([(53,44),(103,44),(153,44),(76,91),(129,91)]):entry.append(('M25',j+1,x,z,13.0,15.5))
for size,n,x,z,r,ro in entry: base=base.cut(alongy(r,15,x,-146,z))
# reinforced corner bosses integrated into shell, placed inside back (no pierced sealed volume)
for x in [-179,179]:
 for y in [-129,129]:base=base.union(cyl(5,10,x,y,3))
add('M001','FOND_COQUE_PERCEMENTS_13',base,'shell',notes='3mm nominal walls and back; intended injection thickness, requires draft/rib design; back interior Z=3')
# mounting lugs integrated external to enclosure
for k,(x,y) in enumerate([(-169,-153),(169,-153),(-169,153),(169,153)],1):
 lug=B(25,34,7,x,y,3.5).edges('|Z').fillet(5).cut(cyl(3.7,10,x,y,-1))
 add(f'M{100+k}','PATTE_FIXATION_MURALE',lug,'shell',notes=f'Nominal hole center X={x},Y={y}; spacing 338x306 mm, to confirm structural loading')
# rear pcb support pillars 6 mm nominal, individually separated
for tag,xc,w in [('TBT',-86,185),('HV',100,145)]:
 for i,x in enumerate([xc-w/2+9,xc+w/2-9]):
  for j,y in enumerate([-86,105]):
   wp=cyl(4,6,x,y,3).cut(cyl(1.25,7,x,y,3))
   add(f'F{tag}{i}{j}',f'ENTRETOISE_{tag}_M3',wp,'shell','Fixation',notes='Boss 6mm; drill schematic, insert M3 to define')
# insulating partition, reaches close to bottom and to Z=77
add('I001','CLOISON_DI_ELECTRIQUE',B(3,258,70,17,-4,38),'shell','Isolation',notes='Separator X 15.5..18.5, back Z3..73. 850 C GWFI required; clearances to prove')
# electrical cards side by side
add('E001','PCB_TBT_185X215',B(185,215,1.6,-86,9.5,9.8),'pcb','Electronique',notes='Placeholder: actual STEP needed; bottom Y=-98')
add('E002','PCB_230V_145X215',B(145,215,1.6,100,9.5,9.8),'pcb','Electronique',notes='Placeholder: actual STEP needed; bottom Y=-98')
# PSU and relays: 12 in 3 col x 4 rows, PSU atop
add('E003','ALIM_230V_24V_87X52X30',B(87,52,30,105,82,25.6),'metal','Electronique',notes='Bounding box only; nominal location provisional')
for j,y in enumerate([-55,-27,1,29]):
 for i,x in enumerate([59,101,143]):add(f'R{j*3+i+1:02d}','RELAIS_230VAC',B(23,20,22,x,y,21.6),'black','Electronique',notes='Placeholder: twelve individual relays, dimensions indicative')
add('TH001','BORNIER_230V_27_PAS_5p08',B(137.2,12,14,100,-91,17.6),'hv','Electronique',notes='27 terminals at 5.08mm pitch, schematic continuous volume; terminals face downward')
for i,x in enumerate([-161,-125,-89,-53,-17],1):add(f'TL{i:02d}','BORNIER_TBT_BAS',B(27,12,14,x,-91,17.6),'lv','Electronique')
# 13 cable gland bodies, with independent nuts (each physical part in BOM), all vertical -Y
for sz,n,x,z,r,outer in entry:
 body=alongy(outer,20,x,-159,z).cut(alongy(r-2,22,x,-160,z))
 # principal gland exits below y=-140, overlap with drilled shell proper
 add(f'PG{sz}{n:02d}',f'PRESSE_ETOUPE_{sz}',body,'black','Presse-etoupe',notes=f'Axis (-Y); bore shell radius {r}mm; nominal centers x={x},z={z}')
 nut=alongy(outer+2.5,4,x,-136,z).cut(alongy(r-1.5,5,x,-136.5,z))
 add(f'EC{sz}{n:02d}',f'ECROU_{sz}',nut,'black','Presse-etoupe')
# FIP gasket seat about upper perimeter and decorative perimeter gasket at Z~134
seal=B(378,278,1.5,0,0,134.75).edges('|Z').fillet(11).cut(B(374,274,3,0,0,134.75).edges('|Z').fillet(9))
add('J001','JOINT_PERIPHERIQUE_CONTINU',seal,'seal','Etancheite',notes='PROVISIONAL seal on TOP OF WALLS (X 187..189; Y 137..139). Groove and mating compression rib need supplier seal profile and compression data')
# interior swing frame; occupies around z120, display window exact physical cut
panel=B(347,248,4,0,0,120).edges('|Z').fillet(9).cut(B(158,90,8,-40,34,120))
for x in [-113,-67,-21,25]:panel=panel.cut(cyl(10.5,8,x,-83,117))
panel=panel.cut(cyl(8,8,123,-82,117))
for y in [72,51,30,9]: panel=panel.cut(cyl(4,8,129,y,117))
add('P001','PANNEAU_INTERIEUR_PC_ABS',panel,'panel',notes='Dielectric swing panel, screen window 158x90, module 165x104 behind retained by four brackets; user controls on interface PCB')
# Screen retention clips: schematic, must align with real module screw holes
for i,(x,y) in enumerate([(-124,-22),(44,-22),(-124,90),(44,90)],1):
 add(f'BR{i:02d}','BRIDE_MAINTIEN_ECRAN',B(16,11,3,x,y,113),'panel','Fixation',notes='Bracket placeholder, align with exact screen STEP and M3 insert')
# display and CPU behind panel; 5.25mm display module
add('E004','MODULE_ECRAN_165_104_5p25',B(165,104,5.25,-40,34,115.1),'black','Electronique',notes='Active 154x86 mm')
add('E005','DALLE_ACTIVE_154X86',B(154,86,.6,-40,34,117.9),'hv','Electronique')
add('E006','PCB_CPU_200X120',B(200,120,1.6,-40,30,96),'pcb','Electronique',notes='Placeholder, real mounting stack must be checked')
# PCB cpu spacers (schematic)
for i,x in enumerate([-130,50]):
 for j,y in enumerate([-20,80]):add(f'FC{i}{j}','ENTRETOISE_CPU_M3',cyl(3.5,10,x,y,99),'shell','Fixation')
# Independent interface PCB behind controls, to connect to CPU using flexible ribbon
add('E007','PCB_INTERFACE_COMMANDES',B(280,42,1.6,-5,-85,113),'pcb','Electronique',notes='Provisional secondary interface PCB with buttons/LED/encoder; flat cable to CPU required')
# Individual operators positioned in front of inner panel
for i,x in enumerate([-113,-67,-21,25],1): add(f'B{i:02d}','POUSSOIR_FACE_AVANT',B(19,19,6,x,-83,125).edges('|Z').fillet(2),'black','Interface')
add('EN001','ENCODEUR_BOUTON_D26_H20',cyl(13,20,123,-82,123),'black','Interface',notes='Must verify clearance to sealed window / door')
for i,(y,col) in enumerate([(72,(.1,.9,.17)),(51,(.95,.10,.12)),(30,(1,.69,.05)),(9,(.95,.1,.12))],1):
 wp=cyl(3.7,4,129,y,122);A.add(wp.val(),name=f'LED0{i}_VOYANT',color=cq.Color(*col));parts.append((f'L{i:02d}','VOYANT',wp.val()));inventory.append([f'L{i:02d}','VOYANT','Interface',1,'variable','green red yellow red flashing via firmware'])
# hinge barrels and pins for inner panel separated
for n,y in enumerate([-85,85],1):
 add(f'HI{n}A','CHARNIERE_PANNEAU_A',B(9,30,9,-177,y,116),'shell','Articulation')
 add(f'HI{n}B','AXE_PANNEAU_PLASTIQUE',alongy(2.4,32,-177,y-16,116),'black','Articulation')
# DOOR FRAME: 3-mm PC sheet mechanically retained. Datum outer face z=156.
# The 350x250 glazing is in a 352x252 pocket (1 mm nominal radial clearance).
frame=B(380,280,20,0,0,146).edges('|Z').fillet(12).cut(B(334,234,24,0,0,146).edges('|Z').fillet(7))
frame=frame.cut(B(352,252,4,0,0,155).edges('|Z').fillet(7))
# Retainer screw pilot bores into framework (blind, from outside)
retainer_points=[(-120,-132),(0,-132),(120,-132),(-120,132),(0,132),(120,132),(-182,-66),(-182,66),(182,-66),(182,66)]
for x,y in retainer_points:
 frame=frame.cut(cyl(2.05,7,x,y,150))
add('D001','CADRE_PORTE_PC_AVEC_AVANT_TROUS_M3',frame,'black',notes='Ten blind pilot holes diameter 4.1 mm x 6 mm nominal; MUST adjust to exact M3 heat-set insert datasheet before installing')
window=B(350,250,3,0,0,156.5).edges('|Z').fillet(6)
add('D002','VITRE_PC_TRANSPARENTE_UV',window,'clear',notes='350x250x3 nominal PC flat glazing, unpierced, clearance 1 mm per side to nominal pocket')
# gasket bed between glazing and lower ledge: compression needs supplier-selected tape thickness
seal_glass=B(350,250,1,0,0,153.5).cut(B(336,236,3,0,0,153.5))
add('J002','JOINT_PLAT_VITRE_EDPM_PROVISOIRE',seal_glass,'seal','Etancheite',notes='Conceptual EPDM adhesive-cellular ring, 7mm strip; actual thickness/compression to be dimensioned')
# glass retaining strips: screw clearance bores in solid portions outside glass (no glass holes)
retainers=[('HAUT',0,126,354,20),('BAS',0,-126,354,20),('GAUCHE',-176,0,20,238),('DROITE',176,0,20,238)]
for idx,(nm,x,y,w,h) in enumerate(retainers,1):
 rail=B(w,h,3,x,y,159.5)
 pts=[(px,py) for px,py in retainer_points if (abs(py)>130 if nm in ('HAUT','BAS') else abs(px)>180) and (py>0 if nm=='HAUT' else py<0 if nm=='BAS' else px<0 if nm=='GAUCHE' else px>0)]
 for px,py in pts: rail=rail.cut(cyl(1.65,5,px,py,157.2))
 add(f'RV{idx:02d}',f'BRIDE_VITRE_{nm}_10TROUS',rail,'black','Fixation',notes='Separate removable rail, M3 clearance dia 3.3; verify intersections at corners and glass pressure')
# M3 inserted sleeves and screws, simplified unthreaded hardware models; not printed
for i,(x,y) in enumerate(retainer_points,1):
 insert=cyl(2.0,5,x,y,151).cut(cyl(1.25,5.2,x,y,150.9))
 add(f'IV{i:02d}','INSERT_LAITON_M3_MODELE',insert,'metal','Quincaillerie',notes='Nominal OD4 x L5, real insert and plastic pilot MUST come from supplier data; do not 3D print')
 screw=cyl(1.48,9,x,y,151).union(cyl(2.7,1.6,x,y,160))
 add(f'SV{i:02d}','VIS_M3_L10_TETE_PAN',screw,'metal','Quincaillerie',notes='Smooth cylinder for assembly orientation; use stainless steel M3 actual; position/length provisional')
# Mating seal compression rib on door underside, schematic only
rib=B(377,277,1.5,0,0,136.75).edges('|Z').fillet(11).cut(B(373,273,4,0,0,136.75).edges('|Z').fillet(9))
add('D003','NERVURE_APPUI_JOINT_PORTE',rib,'black','Etancheite',notes='Face-to-face with gasket on wall top. Compression not simulated; dimensions provisional')
for n,y in enumerate([-92,92],1):
 add(f'HD{n}A','CHARNIERE_PORTE_CORPS',B(13,36,15,-191,y,140),'black','Articulation')
 add(f'HD{n}B','AXE_CHARNIERE_PORTE',alongy(2.4,38,-191,y-19,141),'shell','Articulation')
for n,y in enumerate([-88,88],1):
 add(f'VD{n}','FERMETURE_QUART_DE_TOUR',B(9,27,10,190,y,141),'black','Fermeture',notes='Provisional housing; retained sealing solution TBD')
# Modular wall sections joiner tabs, intended as pilot pieces; main moulded shell remains one piece.
for axis in ['GAUCHE','DROITE']:
 for k,y in enumerate([-86,0,86],1):
  x=-184 if axis=='GAUCHE' else 184
  plate=B(18,34,3,x,y,12)
  for yy in [y-9,y+9]: plate=plate.cut(cyl(1.7,5,x,yy,9.5))
  add(f'PL{axis[:1]}{k}',f'PLAQUETTE_JONCTION_{axis}_{k}',plate,'shell','Fixation',notes='Prototype splice plate, size 18x34x3, two M3 clearance holes dia3.4; matching shell holes to be drilled on physical prototype')
# Three hinge barrel demo assemblies with clearance: simple hardware not a verified revolute joint.
for hinge_name,x,z,ys in [('PORTE',-191,141,[-92,92]),('PANNEAU',-177,116,[-85,85])]:
 for idx,y in enumerate(ys,1):
  ear=cyl(5.5,1.8,x,y-12,z).cut(cyl(2.6,2.2,x,y-12,z))
  # These are z-axis pin guide washers, not hinge barrel geometry. Export separately for fit trial.
  add(f'BC{hinge_name[:1]}{idx}',f'BAGUE_ESSAI_CHARNIERE_{hinge_name}',ear,'shell','Articulation',notes='Test ring only, NOT collision-checked with barrel or swing; actual hinge axis on Y needs design')
# V6 update from integrated enclosure specification (2026-10-28)
# CPU controller RA8D1; two back boards have dedicated CAN FD co-processors.
# Additional discrete geometry for 12 three-position overrides (Auto/0/1) on 230-V section.
for i in range(12):
 x=52+(i%4)*31
 y=-14+(i//4)*23
 add(f'FRC{i+1:02d}','COMMUTATEUR_FORCAGE_AUTO_0_1',B(17,12,7,x,y,39),'black','Electronique','', 'Simplified bounding volume; do not infer real PCB feasibility from this mock-up')
# power / LV coprocessor placeholders: only schematic outline, actual CAD required.
add('U001','COPROCESSEUR_TBTS_CANFD',B(12,12,2,-122,64,13),'metal','Electronique',notes='Part identifier placeholder: Renesas RA4E2 or STM32G0B1, selection unconfirmed')
add('U002','COPROCESSEUR_PUISSANCE_CANFD',B(12,12,2,151,65,13),'metal','Electronique',notes='Dedicated power controller / CAN FD, schematic placeholder')
# Service ports represented by abstract connector envelopes (their physical locations await electrical layout).
for code,lab,x in [('COM1','ETHERNET_RJ45',-97),('COM2','USB_C_SERVICE',-47),('COM3','RS485_ISOLEE',3),('COM4','CAN_FD_EXTENSION',53)]:
 add(code,lab,B(20,12,12,x,80,91),'black','Electronique',notes='Connector bounding box only, not validated PCB footprint or user access')
# Low-voltage 79-terminal double-deck representation to supersede the five former simple blocks.
add('TL079','BORNIER_TBTS_79_POSITIONS_DEUX_ETAGES_GABARIT',B(172,16,21,-87,-91,23),'lv','Electronique',notes='79 contacts, nominal pitch 3.5 mm with multiple sections and two decks; schematic overall length requires real terminal datasheet. Legacy TL01..TL05 placeholders retained for traceability; suppress after real PCB integration')
# generate files
A.save(P+'/ASSEMBLAGE_COMPLET_V6.step')
import collections
rows=inventory
with open(P+'/NOMENCLATURE_DETAILLEE.csv','w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f,delimiter=';');w.writerow(['Reference','Designation','Famille','Quantite','Matériau_apparent','Notes']);w.writerows(rows)
# STEP and STL per independent solid; STL meshes are for fit checks, tessellation 0.18mm
stl_dir=P+'/PIECES_STL';os.makedirs(stl_dir,exist_ok=True)
for code,label,solid in parts:
 try: cq.exporters.export(solid,f'{stl_dir}/{code}_{label}.stl',tolerance=0.18,angularTolerance=0.25)
 except Exception as err: print('STL FAILED',code,repr(err))
# one file per independent solid; STEP files in zip
single_dir=P+'/PIECES_STEP';os.makedirs(single_dir,exist_ok=True)
for code,label,solid in parts:
 cq.exporters.export(solid,f'{single_dir}/{code}_{label}.step')
notes="""REVISION V6 — PRELIMINARY MECHANICAL ASSEMBLY, NOT CERTIFIED
Units mm. X width, Y height, Z depth from back to front. Envelope 380 x 280 x 160 excluding mounting lugs and glands.
Inherited V4 features and new V5 mechanical provisions: main walls and back now 3 mm nominal; gasket ring on wall TOP at z~134 instead of in opening; conceptual mating door seal rib; screen aperture 158x90, screen module 165x104 held from behind by four provisional brackets; separate interface PCB for buttons, encoder and LEDs; 27-way HV terminal block schematic 137.2 mm; gland nuts on internal side of bottom wall; CPU/display spacers shifted to reduce stacking collision; glazing 350x250x3 with 352x252 pocket and four retainer rails. All 13 glands only on bottom face (-Y).
Still NOT validated: injection draft angles (to be added by DFM), wall rib layout, actual hardware/screw pattern, hinge motion, gasket groove profile/compression, UV and electrical ratings, module placements and collisions, full wiring clearances, cable gland spacing and fastening access, IP65/IK08 tests, isolation clearance, wall loading.
NOTE: realistic nominal models can overlap where seal compression would occur; collision-free motion and assembly checks have not been performed. Do not energize with 230V.
Before manufacturing: integrate supplier STEP files of PCB, display, controls, relays, PSU, terminals and glands; select gasket catalogue profile; define moulding materials and tolerances, fillets/draft, inserts, actual fastening and individual assembly drawings.
V5 additions: independently removable glazing retainer rails with M3 through holes; 10 simplified brass insert bodies and screws; conceptual glazing gasket; six splice/joining plates with 2 M3 holes; separated STEP and STL exports. IMPORTANT: existing V4 base and frame remains monolithic in this assembly; to make it fit a 220 mm printer it must be split into printed sections via CAD Boolean sectioning and have matching receiver holes, not simply printed as-is. Joining plates are independent prototypes and NOT installed to fully mating holes. Hinge barrels still from V4 and test washers are indicative; actual motion not validated. Do not treat generic screws and inserts as hardware specs. Test gland cable routing and connector clearances. Contour faces and component AABB volumes are not enough to certify assembly or IP65.
Prototype parts are conceptual CAD geometry, not production release.
"""
open(P+'/DOSSIER_TECHNIQUE_LIRE.txt','w').write(notes)
with zipfile.ZipFile(str(Path(__file__).resolve().parent / 'COFFRET_V6_BUREAU_ETUDES_PROTOTYPAGE.zip'),'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for root,ds,fs in os.walk(P):
  for f in fs:z.write(os.path.join(root,f),os.path.relpath(os.path.join(root,f),P))
 z.write(__file__,'SOURCE_CAD/build_v5.py')
print('Created',len(parts),'parts',os.path.getsize(P+'/ASSEMBLAGE_COMPLET_V6.step'),os.path.getsize(str(Path(__file__).resolve().parent / 'COFFRET_V6_BUREAU_ETUDES_PROTOTYPAGE.zip')))
