from build_test import *
for name in ('SquareCut_Seed','EqualHolePair_Seed','RadialHole_Seed'):
    f=model.FeatureByName(name)
    d=com(f,'GetDefinition')
    if not d.AccessSelections(model,null()):raise RuntimeError('access '+name)
    d.BothDirections=True
    d.SetEndCondition(True,1)
    d.SetEndCondition(False,1)
    if not f.ModifyDefinition(d,model,null()):raise RuntimeError('modify '+name)
    model.ForceRebuild3(False)
    check=com(f,'GetDefinition')
    print(name,'BothDirections',com(check,'BothDirections'),
          'ends',com(check,'GetEndCondition',True),com(check,'GetEndCondition',False),flush=True)
    job.checkpoint()
data=collect_geometry_measurements(model)
print('HOLE_LENGTHS',[(h['diameter_mm'],h['axial_length_mm']) for h in data['holes']],flush=True)
save_preview(model,str(OUT/'all_features_front.bmp'),'front',1800,1200)
save_preview(model,str(OUT/'all_features_isometric.bmp'),'isometric',1800,1200)
