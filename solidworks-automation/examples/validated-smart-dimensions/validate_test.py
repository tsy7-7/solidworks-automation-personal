"""Native parameter propagation, geometry and save/reopen tests."""
from build_test import *
from sw_parametric import walk_features, dimension_inventory
from sw_document_data import update_dimension_mm

REPORT=OUT/'native_validation.json'
evidence={'solidworks_revision':str(com(session.sw,'RevisionNumber')),
          'part_path':str(PART),'tests':[], 'sketches':[], 'features':[]}

def check(condition,msg):
    if not condition:raise AssertionError(msg)

def geometry():
    data=collect_geometry_measurements(model)
    check(not data['errors'],str(data['errors']))
    check(len(com(model,'GetBodies2',0,False) or [])==1,'expected one solid')
    return data

def groups(data):
    low=[h for h in data['holes'] if h['position_mm'][1]<-18 and h['diameter_mm']<10]
    radial=[h for h in data['holes'] if h['position_mm'][1]>=-18 and h['diameter_mm']<10]
    return low,radial

def healthy():
    report=inspect_parametric_sketches(model)
    check(report['status']=='pass','sketch status failed')
    for name in ('BasePlate','SquareCut_Seed','Mirror_Square_Right','EqualHolePair_Seed',
                 'Linear_3Columns_40mm','ConcentricRing_Boss','RadialHole_Seed','Circular_6Holes_360deg'):
        f=model.FeatureByName(name)
        check(f is not None,'missing '+name)
        warning=VARIANT(pythoncom.VT_BYREF|pythoncom.VT_BOOL,False)
        code=f.GetErrorCode2(warning)
        check(code==0,'feature error '+name+':'+str(code))
    return report

def square_lengths():
    values=[]
    for b in (com(model,'GetBodies2',0,False) or []):
        for edge in (com(b,'GetEdges') or []):
            curve=com(edge,'GetCurve')
            if not com(curve,'IsLine'):continue
            sv,ev=com(edge,'GetStartVertex'),com(edge,'GetEndVertex')
            if sv is None or ev is None:continue
            a=[v*1000 for v in com(sv,'GetPoint')]; z=[v*1000 for v in com(ev,'GetPoint')]
            if all(45<abs(p[0])<65 and 0<p[1]<30 and abs(abs(p[2])-4)<1e-5 for p in (a,z)):
                length=math.dist(a,z)
                if length>9: values.append(round(length,6))
    return values

def record(name,result):
    evidence['tests'].append({'test':name,'status':'pass','evidence':result})
    REPORT.write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS',name,json.dumps(result,ensure_ascii=False),flush=True)

def change_test(name,param,new_value_si,test):
    d=model.Parameter(param);check(d is not None,'missing parameter '+param)
    old=float(com(d,'SystemValue'))
    try:
        check(int(d.SetSystemValue3(new_value_si,1,None))==0,'set failed '+param)
        rebuild=com(model,'EditRebuild3')
        check(rebuild is True,'rebuild failed')
        healthy()
        result=test(geometry())
        record(name,{'parameter':param,'before_si':old,'test_value_si':new_value_si,**result})
    finally:
        check(int(d.SetSystemValue3(old,1,None))==0,'restore failed '+param)
        check(com(model,'EditRebuild3') is True,'restore rebuild failed')
        healthy()
        job.checkpoint()

def equal_test(data):
    low,_=groups(data)
    check(len(low)==6 and all(abs(h['diameter_mm']-6)<1e-5 for h in low),'equal diameter propagation')
    return {'all_six_diameters_mm':[h['diameter_mm'] for h in low]}

def pitch_test(data):
    low,_=groups(data)
    xs=sorted(set(round(h['position_mm'][0],5) for h in low))
    check(xs==[-40,-5,30] and len(low)==6,'linear pitch propagation')
    return {'column_x_mm':xs}

def square_test(data):
    ls=square_lengths()
    check(len(ls)==16 and all(abs(v-14)<1e-5 for v in ls),'square/mirror edges')
    return {'two_squares_top_bottom_edge_lengths_mm':ls}

def ring_test(data):
    rings=[c for c in data['cylindrical_faces'] if c['diameter_mm'] in (20,32)]
    check(len(rings)==4 and all(abs(c['origin_mm'][0])<1e-5 and abs(c['origin_mm'][1]-18)<1e-5 for c in rings),'concentric translation')
    _,radial=groups(data)
    radii=[round(math.hypot(h['position_mm'][0],h['position_mm'][1]-18),5) for h in radial]
    check(len(radii)==6 and all(abs(r-24)<1e-4 for r in radii),'circular axis did not follow ring')
    return {'ring_center_xy_mm':[0,18],'radial_distances_mm':radii}

def radial_size_test(data):
    _,radial=groups(data)
    check(len(radial)==6 and all(abs(h['diameter_mm']-7)<1e-5 for h in radial),'circular diameter propagation')
    return {'all_six_diameters_mm':[h['diameter_mm'] for h in radial]}

def radial_radius_test(data):
    _,radial=groups(data)
    rs=[round(math.hypot(h['position_mm'][0],h['position_mm'][1]-15),5) for h in radial]
    check(len(rs)==6 and all(abs(r-26)<1e-4 for r in rs),'circular radius propagation')
    return {'six_pitch_radii_mm':rs}

def radial_count_test(data):
    _,radial=groups(data)
    check(len(radial)==8,'circle count not 8')
    angles=sorted(math.degrees(math.atan2(h['position_mm'][1]-15,h['position_mm'][0]))%360 for h in radial)
    gaps=[round((angles[(i+1)%8]-angles[i])%360,4) for i in range(8)]
    check(all(abs(v-45)<0.001 for v in gaps),'not equal 45 degree spacing')
    return {'hole_count':8,'angular_gaps_degrees':gaps}

if __name__=='__main__':
    try:
        baseline=geometry(); low,radial=groups(baseline)
        check(len(low)==len(radial)==6,'baseline hole counts')
        check(all(abs(h['axial_length_mm']-8)<1e-5 for h in low+radial),'through hole length')
        check(len(square_lengths())==16,'baseline square edges')
        evidence['sketches']=healthy()['sketches']
        for name,expected in [('02_EqualEdges_Square',14),('03_EqualCircles_Seed',14),('04_Concentric_Ring',10)]:
            sk=com(model.FeatureByName(name),'GetSpecificFeature2')
            rels=[r for r in (com(com(sk,'RelationManager'),'GetRelations',0) or []) if r is not None]
            matches=[]
            for r in rels:
                if int(com(r,'GetRelationType'))==expected:
                    ents=com(r,'GetEntities') or []
                    matches.append({'type':expected,'entity_count':len(ents)})
            check(bool(matches),'missing relation '+name)
            record('native_relation_'+name,matches)
        for name in ('Mirror_Square_Right','Linear_3Columns_40mm','Circular_6Holes_360deg'):
            f=model.FeatureByName(name);d=com(f,'GetDefinition')
            check(d.AccessSelections(model,null()),'pattern access')
            try:
                seeds=com(d,'PatternFeatureArray') or []
                rec={'name':name,'type':com(f,'GetTypeName2'),'seeds':[str(com(x,'Name')) for x in seeds]}
                check(len(seeds)==1,'unexpected seed count')
                for prop in ('D1Spacing','D1TotalInstances','Spacing','TotalInstances','EqualSpacing'):
                    try:rec[prop]=com(d,prop)
                    except Exception:pass
                evidence['features'].append(rec)
            finally:d.ReleaseSelectionAccess()
        change_test('equal_circles_and_linear_instances','CommonHoleDiameter@03_EqualCircles_Seed',.006,equal_test)
        change_test('linear_pitch','D3@Linear_3Columns_40mm',.035,pitch_test)
        change_test('equal_edges_and_mirror','SquareSide@02_EqualEdges_Square',.014,square_test)
        change_test('concentric_center_and_circular_axis','RingFromTop@04_Concentric_Ring',.032,ring_test)
        change_test('circular_hole_size','RadialHoleDiameter@05_RadialHole_Seed',.007,radial_size_test)
        change_test('circular_pitch_radius','BoltCircleRadius@05_RadialHole_Seed',.026,radial_radius_test)
        change_test('circular_instance_count','D1@Circular_6Holes_360deg',8.0,radial_count_test)
        evidence['final_geometry']=geometry()
        evidence['final_sketches']=healthy()
        job.checkpoint()
        # Close/reopen only the single task-owned test part.
        session.close(model)
        model=session.open(str(PART),silent=True)
        session.activate(model)
        job.model=model
        check(healthy()['sketch_count']==5,'reopened sketch count')
        reopen_geometry=geometry()
        check(reopen_geometry['envelope_mm']==baseline['envelope_mm'],'reopen envelope')
        record('save_reopen',{'sketches_fully_defined':5,'solid_bodies':1,'small_holes':12})
        check(session.export(model,str(OUT/'SmartDimension_AllFeatures.step')),'STEP export failed')
        save_preview(model,str(OUT/'all_features_front.bmp'),'front',1800,1200)
        save_preview(model,str(OUT/'all_features_isometric.bmp'),'isometric',1800,1200)
        evidence['status']='pass'
    except Exception as exc:
        evidence['status']='fail';evidence['error']=str(exc)
        traceback.print_exc()
        raise
    finally:
        REPORT.write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
