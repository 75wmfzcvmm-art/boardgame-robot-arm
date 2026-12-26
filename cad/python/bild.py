"""Schneller Renderer (VTK, offscreen)."""
import vtk, numpy as np, cadquery as cq
vtk.vtkObject.GlobalWarningDisplayOff()
_c = {}
def poly(shape, tol=0.15, ang=0.3):
    k = shape.hashCode() if hasattr(shape, "hashCode") else id(shape)
    v, f = shape.tessellate(tol, ang)
    P = vtk.vtkPoints(); [P.InsertNextPoint(p.x, p.y, p.z) for p in v]
    C = vtk.vtkCellArray()
    for a, b, c in f:
        C.InsertNextCell(3); C.InsertCellPoint(a); C.InsertCellPoint(b); C.InsertCellPoint(c)
    d = vtk.vtkPolyData(); d.SetPoints(P); d.SetPolys(C)
    n = vtk.vtkPolyDataNormals(); n.SetInputData(d); n.SetFeatureAngle(30); n.SplittingOn(); n.ConsistencyOff(); n.Update()
    return n.GetOutput()
def rgb(h): h = h.lstrip("#"); return tuple(int(h[i:i+2], 16)/255 for i in (0, 2, 4))
def bild(items, path, pos, ziel=None, size=(1400, 1000), zoom=1.0, schnitt=None, kanten=True, para=False, bg="#f4f5f7"):
    """items: [(shape, farbe, alpha)], pos: Blickrichtung (Vektor von Ziel zur Kamera), schnitt: (punkt, normale)"""
    R = vtk.vtkRenderer(); R.SetBackground(*rgb(bg)); W = vtk.vtkRenderWindow(); W.SetOffScreenRendering(1); W.SetMultiSamples(4); W.SetSize(*size); W.AddRenderer(R)
    bb = vtk.vtkBoundingBox()
    for it in items:
        s, c = it[0], it[1]; a = it[2] if len(it) > 2 else 1.0
        s = s.val() if hasattr(s, "val") else s
        d = poly(s); bb.AddBounds(d.GetBounds())
        m = vtk.vtkPolyDataMapper(); m.SetInputData(d); m.ScalarVisibilityOff()
        if schnitt:
            pl = vtk.vtkPlane(); pl.SetOrigin(*schnitt[0]); pl.SetNormal(*schnitt[1]); m.AddClippingPlane(pl)
        A = vtk.vtkActor(); A.SetMapper(m); q = A.GetProperty(); q.SetColor(*rgb(c)); q.SetOpacity(a); q.SetAmbient(0.28); q.SetDiffuse(0.75); q.SetSpecular(0.15); q.SetSpecularPower(20)
        if schnitt: b = vtk.vtkProperty(); b.SetColor(*(0.6*x for x in rgb(c))); b.SetAmbient(0.6); A.SetBackfaceProperty(b)
        R.AddActor(A)
        if kanten and a > 0.5:
            e = vtk.vtkFeatureEdges(); e.SetInputData(d); e.BoundaryEdgesOn(); e.FeatureEdgesOn(); e.SetFeatureAngle(35); e.ManifoldEdgesOff(); e.NonManifoldEdgesOff()
            em = vtk.vtkPolyDataMapper(); em.SetInputConnection(e.GetOutputPort()); em.ScalarVisibilityOff()
            if schnitt: em.AddClippingPlane(pl)
            ea = vtk.vtkActor(); ea.SetMapper(em); ea.GetProperty().SetColor(0.12, 0.14, 0.17); ea.GetProperty().SetLineWidth(1.0); R.AddActor(ea)
    b = [0]*6; bb.GetBounds(b); z = ziel or ((b[0]+b[1])/2, (b[2]+b[3])/2, (b[4]+b[5])/2)
    p = np.array(pos, float); p /= np.linalg.norm(p); r = bb.GetDiagonalLength()
    cam = R.GetActiveCamera(); cam.SetFocalPoint(*z); cam.SetPosition(*(np.array(z) + p*r*2)); cam.SetViewUp(*((0, 0, 1) if abs(p[2]) < 0.95 else (1, 0, 0)))
    if para: cam.ParallelProjectionOn(); cam.SetParallelScale(r/2/zoom)
    else: cam.SetViewAngle(28); cam.Zoom(zoom)
    R.ResetCameraClippingRange()
    l = vtk.vtkLight(); l.SetLightTypeToCameraLight(); l.SetPosition(0.6, 0.9, 1); l.SetIntensity(0.9); R.AddLight(l)
    l2 = vtk.vtkLight(); l2.SetLightTypeToCameraLight(); l2.SetPosition(-0.8, 0.2, 0.6); l2.SetIntensity(0.35); R.AddLight(l2)
    W.Render(); g = vtk.vtkWindowToImageFilter(); g.SetInput(W); g.ReadFrontBufferOff(); g.Update()
    w = vtk.vtkPNGWriter(); w.SetFileName(path); w.SetInputConnection(g.GetOutputPort()); w.Write()
W_, O_, G_, D_, S_, M_ = "#eceef0", "#e8731a", "#9aa1aa", "#30353d", "#1d1f22", "#b9bec6"
