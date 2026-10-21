"""Native SW2026 integration specimen. Resume one task-owned document.

API signatures verified from installed SW2026 interop. Mirror marks: seed=1,
plane=2; linear pattern marks direction=1, seed=4 (official API help).
"""
import sys, json, math, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from sw_session import SolidWorksSession
from sw_connect import get_com_member as com, create_empty_dispatch_variant as null
from sw_part import start_sketch, end_sketch, extrude_midplane, _ensure_sketch_selected
from sw_parametric import add_driving_dimension, sketch_feature, sketch_evidence, inspect_parametric_sketches
from sw_review import save_preview, collect_geometry_measurements
import pythoncom
from win32com.client import VARIANT

OUT=Path(__file__).resolve().parent / 'generated'
OUT.mkdir(parents=True, exist_ok=True)
PART=OUT/'SmartDimension_AllFeatures.SLDPRT'
session=SolidWorksSession(visible=True)
job=session.part_job(str(PART), job_id='smart-dimension-integration-20261021',
                     parameters={'width':140,'height':100,'thickness':8})
model=job.model
sm=model.SketchManager

def sel(items, marks=None):
    model.ClearSelection2(True)
    for i,item in enumerate(items):
        data=com(model.SelectionManager,'CreateSelectData')
        data.Mark=0 if marks is None else marks[i]
        if not item.Select4(i>0,data): raise RuntimeError('entity selection failed')

def relation(kind,*items):
    sel(items)
    model.SketchAddConstraints(kind)
    model.ClearSelection2(True)

def origin_relation(point):
    sel([point])
    if not any(model.Extension.SelectByID2(n,'EXTSKETCHPOINT',0,0,0,True,0,null(),0)
               for n in ('Point1@Origin','点1@原点')): raise RuntimeError('origin selection')
    model.SketchAddConstraints('sgCOINCIDENT')
    model.ClearSelection2(True)

def origin_point():
    model.ClearSelection2(True)
    if not any(model.Extension.SelectByID2(n,'EXTSKETCHPOINT',0,0,0,False,0,null(),0)
               for n in ('Point1@Origin','点1@原点')): raise RuntimeError('origin selection')
    p=model.SelectionManager.GetSelectedObject6(1,-1)
    model.ClearSelection2(True)
    return p

def dim(items,name,value,kind,pos):
    result=add_driving_dimension(model,items,name,value,kind=kind,text_position_mm=pos)
    print('DIM',result,value,flush=True)
    return result

def begin(name):
    if model.FeatureByName(name) is not None: raise RuntimeError('existing sketch: '+name)
    start_sketch(model,'Front Plane')
    f=sketch_feature(model); f.Name=name
    sm.AddToDB=False
    return f

def point_xy(p):return (float(com(p,'X'))*1000,float(com(p,'Y'))*1000)
def segments(name):return list(com(com(model.FeatureByName(name),'GetSpecificFeature2'),'GetSketchSegments') or [])
def nearest_point(name,x,y):
    ps=[]
    for s in segments(name):
        for method in ('GetStartPoint2','GetEndPoint2'):
            try:ps.append(com(s,method))
            except Exception:pass
    return min(ps,key=lambda p:(point_xy(p)[0]-x)**2+(point_xy(p)[1]-y)**2)

def rectangle(x1,y1,x2,y2):
    return list(sm.CreateCornerRectangle(x1/1000,y1/1000,0,x2/1000,y2/1000,0))

def snapshot(name):
    model.ClearSelection2(True)
    save_preview(model,str(OUT/(name+'.bmp')),'front',1800,1200)

def finish(name):
    ev=sketch_evidence(model.FeatureByName(name)); print('SKETCH',json.dumps(ev),flush=True)
    sketch=com(model.FeatureByName(name),'GetSpecificFeature2')
    rm=com(sketch,'RelationManager')
    ev['relation_types']=[int(com(r,'GetRelationType')) for r in (com(rm,'GetRelations',0) or []) if r is not None]
    (OUT/(name+'-evidence.json')).write_text(json.dumps(ev,indent=2),encoding='utf-8')
    snapshot(name)
    return end_sketch(model)

def cut(sketchname,feature_name):
    _ensure_sketch_selected(model,sketchname)
    f=model.FeatureManager.FeatureCut4(False,False,False,1,1,0.01,0.01,
        False,False,False,False,0,0,False,False,False,False,False,
        True,True,False,False,False,0,0,False,False)
    if f is None:raise RuntimeError('cut failed '+feature_name)
    f.Name=feature_name
    return f

def verify_feature(name):
    f=model.FeatureByName(name)
    return f is not None and inspect_parametric_sketches(model)['status']=='pass'

def body(m):
    begin('01_Base_140x100')
    lines=rectangle(-70,-50,70,50)
    # Native rectangle supplies closure and H/V; anchor ONLY the base to origin.
    p=nearest_point('01_Base_140x100',-70,-50)
    op=origin_point()
    dim([p,op],'BaseHalfWidth',70,'horizontal',(-35,-68,0))
    dim([p,op],'BaseHalfHeight',50,'vertical',(-88,-25,0))
    horizontal=max(lines,key=lambda s:abs(point_xy(com(s,'GetEndPoint2'))[0]-point_xy(com(s,'GetStartPoint2'))[0]))
    vertical=max(lines,key=lambda s:abs(point_xy(com(s,'GetEndPoint2'))[1]-point_xy(com(s,'GetStartPoint2'))[1]))
    dim([horizontal],'PlateWidth',140,'horizontal',(0,66,0))
    dim([vertical],'PlateHeight',100,'vertical',(86,0,0))
    name=finish('01_Base_140x100')
    f=extrude_midplane(model,name,0.008)
    if f is None:raise RuntimeError('base extrusion failed')
    f.Name='BasePlate'

def inspect():
    report=inspect_parametric_sketches(model)
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    print('GEOMETRY',json.dumps(collect_geometry_measurements(model),ensure_ascii=False),flush=True)

def circle(x,y,r):
    sm.AddToDB=True
    try:return sm.CreateCircleByRadius(x/1000,y/1000,0,r/1000)
    finally:sm.AddToDB=False

def square(m):
    name='02_EqualEdges_Square'
    begin(name)
    lines=rectangle(-61,9,-49,21)
    h=max(lines,key=lambda s:abs(point_xy(com(s,'GetEndPoint2'))[0]-point_xy(com(s,'GetStartPoint2'))[0]))
    v=max(lines,key=lambda s:abs(point_xy(com(s,'GetEndPoint2'))[1]-point_xy(com(s,'GetStartPoint2'))[1]))
    relation('sgSAMELENGTH',h,v)
    p=nearest_point(name,-61,21); ref=nearest_point('01_Base_140x100',-70,50)
    dim([h],'SquareSide',12,'horizontal',(-55,31,0))
    dim([p,ref],'LeftEdgeGap',9,'horizontal',(-65.5,57,0))
    dim([p,ref],'TopEdgeGap',29,'vertical',(-80,35.5,0))
    finish(name)
    cut(name,'SquareCut_Seed')

def mirror(m):
    model.ClearSelection2(True)
    if not model.FeatureByName('SquareCut_Seed').Select2(False,1):raise RuntimeError('mirror seed select')
    if not any(model.Extension.SelectByID2(n,'PLANE',0,0,0,True,2,null(),0)
               for n in ('Right Plane','右视基准面')):raise RuntimeError('mirror plane select')
    f=model.FeatureManager.InsertMirrorFeature2(False,False,False,False,0)
    if f is None:raise RuntimeError('native mirror failed')
    f.Name='Mirror_Square_Right'
    model.ClearSelection2(True)

def equal_holes(m):
    name='03_EqualCircles_Seed'
    begin(name)
    a=circle(-40,-35,2.5); b=circle(-40,-23,2.5)
    pa=com(a,'GetCenterPoint2'); pb=com(b,'GetCenterPoint2')
    ref=nearest_point('01_Base_140x100',-70,-50)
    relation('sgSAMELENGTH',a,b)
    relation('sgVERTICALPOINTS2D',pa,pb)
    dim([a],'CommonHoleDiameter',5,'diameter',(-52,-29,0))
    dim([pa,pb],'RowPitch',12,'vertical',(-30,-29,0))
    dim([pa,ref],'SeedFromLeft',30,'horizontal',(-55,-59,0))
    dim([pa,ref],'SeedFromBottom',15,'vertical',(-79,-42.5,0))
    finish(name)
    cut(name,'EqualHolePair_Seed')

def linear(m):
    # Select the base sketch's horizontal line for direction and native cut seed.
    line=max(segments('01_Base_140x100'),key=lambda s:abs(point_xy(com(s,'GetEndPoint2'))[0]-point_xy(com(s,'GetStartPoint2'))[0]))
    start,end=point_xy(com(line,'GetStartPoint2')),point_xy(com(line,'GetEndPoint2'))
    sel([line],[1])
    if not model.FeatureByName('EqualHolePair_Seed').Select2(True,4):raise RuntimeError('linear seed select')
    f=model.FeatureManager.FeatureLinearPattern5(3,0.04,1,0.01,end[0]<start[0],False,
        '', '',False,False,False,False,False,False,True,True,False,False,0,0,False,False)
    if f is None:raise RuntimeError('native linear pattern failed')
    f.Name='Linear_3Columns_40mm'
    model.ClearSelection2(True)

def ring(m):
    name='04_Concentric_Ring'
    begin(name)
    outer=circle(0,15,16); inner=circle(0,15,10)
    po=com(outer,'GetCenterPoint2')
    relation('sgCONCENTRIC',outer,inner)
    relation('sgVERTICALPOINTS2D',po,origin_point())
    top=nearest_point('01_Base_140x100',-70,50)
    dim([po,top],'RingFromTop',35,'vertical',(77,32.5,0))
    dim([outer],'RingOuterDiameter',32,'diameter',(25,38,0))
    dim([inner],'RingInnerDiameter',20,'diameter',(23,3,0))
    finish(name)
    # Midplane annular boss 14 mm total: 3 mm protrusion on both plate faces.
    f=extrude_midplane(model,name,0.014)
    if f is None:raise RuntimeError('ring boss failed')
    f.Name='ConcentricRing_Boss'

def radial_seed(m):
    name='05_RadialHole_Seed'
    begin(name)
    c=circle(0,39,3); pc=com(c,'GetCenterPoint2')
    ring_circle=segments('04_Concentric_Ring')[0]
    pr=com(ring_circle,'GetCenterPoint2')
    relation('sgVERTICALPOINTS2D',pc,pr)
    dim([pc,pr],'BoltCircleRadius',24,'vertical',(33,27,0))
    dim([c],'RadialHoleDiameter',6,'diameter',(-15,45,0))
    finish(name)
    cut(name,'RadialHole_Seed')

def circular(m):
    # A cylindrical ring face is the true local axis reference (center 0,15).
    axis_face=None
    for body_obj in (com(model,'GetBodies2',0,False) or []):
        for face in (com(body_obj,'GetFaces') or []):
            surf=com(face,'GetSurface')
            if bool(com(surf,'IsCylinder')):
                cp=com(surf,'CylinderParams')
                if abs(cp[6]-0.016)<1e-7:
                    axis_face=face;break
    if axis_face is None:raise RuntimeError('ring cylindrical axis face not found')
    sel([axis_face],[1])
    if not model.FeatureByName('RadialHole_Seed').Select2(True,4):raise RuntimeError('radial seed select')
    f=model.FeatureManager.FeatureCircularPattern5(6,2*math.pi,False,'',False,True,False,
        False,False,False,1,0,'',False)
    if f is None:raise RuntimeError('native circular pattern failed')
    f.Name='Circular_6Holes_360deg'
    model.ClearSelection2(True)

if __name__=='__main__':
    command=sys.argv[1] if len(sys.argv)>1 else 'inspect'
    try:
        if command=='body':job.stage('body',body,validate=lambda m:verify_feature('BasePlate'))
        elif command in ('square','mirror','equal_holes','linear','ring','radial_seed','circular'):
            fn,feat={'square':(square,'SquareCut_Seed'),'mirror':(mirror,'Mirror_Square_Right'),
                     'equal_holes':(equal_holes,'EqualHolePair_Seed'),'linear':(linear,'Linear_3Columns_40mm'),
                     'ring':(ring,'ConcentricRing_Boss'),'radial_seed':(radial_seed,'RadialHole_Seed'),
                     'circular':(circular,'Circular_6Holes_360deg')}[command]
            job.stage(command,fn,validate=lambda m:verify_feature(feat))
        elif command=='inspect':inspect()
        else:raise ValueError(command)
        job.checkpoint()
    except Exception:
        traceback.print_exc()
        try:session.save(model,str(PART))
        except Exception:pass
        raise
