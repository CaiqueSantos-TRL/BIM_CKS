# -*- coding: utf-8 -*-
"""Cota automaticamente em lote o perímetro de uma ou mais lajes (Floor) em planta."""

from __future__ import print_function, unicode_literals

import math

from Autodesk.Revit.Exceptions import OperationCanceledException
from pyrevit import DB, UI, forms, revit, script


TITLE = "Cotar Laje"
FLOOR_CATEGORY_ID = DB.ElementId(DB.BuiltInCategory.OST_Floors)
TOP_NORMAL_DOT_THRESHOLD = 0.9
DEFAULT_OFFSET_STR = "0.50"


class FloorSelectionFilter(UI.Selection.ISelectionFilter):
    """Filtro de seleção restrito a elementos Floor da categoria OST_Floors."""

    def AllowElement(self, elem):
        if elem is None or elem.Category is None:
            return False
        return (
            elem.Category.Id == FLOOR_CATEGORY_ID
            and isinstance(elem, DB.Floor)
        )

    def AllowReference(self, reference, position):
        return False


def get_dimension_type_name(dim_type):
    """Obtém o nome legível de um DimensionType de forma compatível com IronPython e CPython."""
    try:
        name = revit.query.get_name(dim_type)
        if name:
            return name
    except Exception:
        pass

    param = (
        dim_type.get_Parameter(DB.BuiltInParameter.ALL_MODEL_TYPE_NAME)
        or dim_type.get_Parameter(DB.BuiltInParameter.SYMBOL_NAME_PARAM)
    )
    if param:
        val = param.AsString()
        if val:
            return val

    try:
        return DB.Element.Name.__get__(dim_type)
    except Exception:
        return ""


def collect_dimension_types(doc, style_type):
    """Coleta e ordena os DimensionTypes do projeto filtrados pelo DimensionStyleType."""
    collector = DB.FilteredElementCollector(doc).OfClass(DB.DimensionType).ToElements()
    matched = [dt for dt in collector if dt.StyleType == style_type]

    named_types = []
    for dt in matched:
        sym_param = dt.get_Parameter(DB.BuiltInParameter.SYMBOL_NAME_PARAM)
        if sym_param is not None:
            sym_name = sym_param.AsString()
            if not sym_name:
                continue
        name = get_dimension_type_name(dt)
        if name:
            named_types.append((name, dt))

    if not named_types:
        for dt in matched:
            name = get_dimension_type_name(dt) or ("Tipo " + dt.Id.ToString())
            named_types.append((name, dt))

    named_types.sort(key=lambda item: item[0].lower())

    counts = {}
    for name, _ in named_types:
        counts[name] = counts.get(name, 0) + 1

    options_map = {}
    labels = []
    for name, dt in named_types:
        if counts[name] > 1:
            label = "{} [ID: {}]".format(name, dt.Id.ToString())
        else:
            label = name
        labels.append(label)
        options_map[label] = dt

    return labels, options_map


def get_selected_or_pick_floors(uidoc, doc):
    """Retorna lista de lajes pré-selecionadas ou solicita seleção múltipla na vista."""
    floors = []
    seen_ids = set()

    for elem_id in uidoc.Selection.GetElementIds():
        elem = doc.GetElement(elem_id)
        if (
            elem is not None
            and isinstance(elem, DB.Floor)
            and elem.Category is not None
            and elem.Category.Id == FLOOR_CATEGORY_ID
        ):
            key = elem.Id.ToString()
            if key not in seen_ids:
                seen_ids.add(key)
                floors.append(elem)

    if floors:
        return floors

    try:
        picked_refs = uidoc.Selection.PickObjects(
            UI.Selection.ObjectType.Element,
            FloorSelectionFilter(),
            "Selecione uma ou mais lajes e clique em Concluir"
        )
    except OperationCanceledException:
        return []
    except Exception:
        return []

    if not picked_refs:
        return []

    for ref in picked_refs:
        elem = doc.GetElement(ref.ElementId)
        if elem is not None and isinstance(elem, DB.Floor):
            key = elem.Id.ToString()
            if key not in seen_ids:
                seen_ids.add(key)
                floors.append(elem)

    return floors


class CotarLajeWindow(forms.WPFWindow):
    """Janela única WPF para configuração rápida e persistência de preferências."""

    resolve_theme = True

    def __init__(self, xaml_file_name, floor_count, linear_labels, radial_labels):
        forms.WPFWindow.__init__(self, xaml_file_name)
        self.confirmed = False
        self.selected_linear_label = None
        self.selected_radial_label = None
        self.offset_meters = None

        self._linear_labels = linear_labels
        self._radial_labels = radial_labels

        self.lblSelectionCount.Text = "{} laje(s) selecionada(s)".format(floor_count)

        cfg = script.get_config()
        saved_linear = cfg.get_option("last_linear_dim", "")
        saved_radial = cfg.get_option("last_radial_dim", "")
        saved_offset = cfg.get_option("last_offset", DEFAULT_OFFSET_STR)

        self._populate_combo(self.cmbLinearStyle, linear_labels, saved_linear)
        if radial_labels:
            self._populate_combo(self.cmbRadialStyle, radial_labels, saved_radial)
        else:
            self.cmbRadialStyle.Items.Clear()
            self.cmbRadialStyle.Items.Add("(Nenhum estilo radial disponível)")
            self.cmbRadialStyle.SelectedIndex = 0
            self.cmbRadialStyle.IsEnabled = False

        offset_text = str(saved_offset).strip() if saved_offset is not None else DEFAULT_OFFSET_STR
        if not offset_text:
            offset_text = DEFAULT_OFFSET_STR
        self.txtOffset.Text = offset_text

    @staticmethod
    def _populate_combo(combo_box, labels, saved_value):
        combo_box.Items.Clear()
        selected_idx = 0
        for idx, label in enumerate(labels):
            combo_box.Items.Add(label)
            if saved_value and label == saved_value:
                selected_idx = idx
        if labels:
            combo_box.SelectedIndex = selected_idx

    def on_apply(self, sender, args):
        raw_offset = (self.txtOffset.Text or "").strip()
        if not raw_offset:
            forms.alert("Informe uma distância de afastamento em metros (ex.: 0.50).", title=TITLE)
            self.txtOffset.Focus()
            return

        try:
            offset_val = float(raw_offset.replace(",", "."))
        except ValueError:
            forms.alert(
                "Valor de afastamento inválido. Informe um número positivo (ex.: 0.50).",
                title=TITLE
            )
            self.txtOffset.Focus()
            self.txtOffset.SelectAll()
            return

        if offset_val <= 0.0:
            forms.alert("A distância de afastamento deve ser maior que zero.", title=TITLE)
            self.txtOffset.Focus()
            self.txtOffset.SelectAll()
            return

        if self.cmbLinearStyle.SelectedIndex < 0 or not self._linear_labels:
            forms.alert("Selecione um estilo de cota linear.", title=TITLE)
            return

        self.selected_linear_label = self._linear_labels[self.cmbLinearStyle.SelectedIndex]
        if self._radial_labels and self.cmbRadialStyle.SelectedIndex >= 0:
            self.selected_radial_label = self._radial_labels[self.cmbRadialStyle.SelectedIndex]
        else:
            self.selected_radial_label = None

        self.offset_meters = offset_val

        # Salva automaticamente a última configuração utilizada
        try:
            cfg = script.get_config()
            cfg.last_linear_dim = self.selected_linear_label
            if self.selected_radial_label:
                cfg.last_radial_dim = self.selected_radial_label
            cfg.last_offset = raw_offset.replace(",", ".")
            script.save_config()
        except Exception:
            pass

        self.confirmed = True
        self.Close()

    def on_cancel(self, sender, args):
        self.confirmed = False
        self.Close()


def iter_solids(geom_elem):
    """Percorre recursivamente um GeometryElement extraindo todos os Solids válidos."""
    if geom_elem is None:
        return

    for geom_obj in geom_elem:
        if isinstance(geom_obj, DB.Solid):
            if geom_obj.Faces is not None and geom_obj.Faces.Size > 0:
                yield geom_obj
        elif isinstance(geom_obj, DB.GeometryInstance):
            inst_geom = geom_obj.GetInstanceGeometry()
            for sub_solid in iter_solids(inst_geom):
                yield sub_solid


def find_top_planar_face(floor, active_view):
    """Localiza a PlanarFace superior da laje (FaceNormal aproximadamente XYZ.BasisZ)."""
    opts = DB.Options()
    opts.ComputeReferences = True
    opts.View = active_view

    geom_elem = floor.get_Geometry(opts)
    candidate_faces = []

    for solid in iter_solids(geom_elem):
        for face in solid.Faces:
            if isinstance(face, DB.PlanarFace):
                dot_z = face.FaceNormal.DotProduct(DB.XYZ.BasisZ)
                if dot_z >= TOP_NORMAL_DOT_THRESHOLD:
                    candidate_faces.append(face)

    if not candidate_faces:
        return None

    candidate_faces.sort(key=lambda f: (round(f.Origin.Z, 4), f.Area), reverse=True)
    return candidate_faces[0]


def compute_face_centroid_xy(face):
    """Calcula um centróide aproximado no plano XY a partir da malha da face."""
    try:
        mesh = face.Triangulate()
        if mesh is not None and mesh.NumTriangles > 0:
            sum_x = 0.0
            sum_y = 0.0
            count = mesh.Vertices.Count
            if count > 0:
                for idx in range(count):
                    pt = mesh.Vertices[idx]
                    sum_x += pt.X
                    sum_y += pt.Y
                return DB.XYZ(sum_x / count, sum_y / count, face.Origin.Z)
    except Exception:
        pass
    return face.Origin


def is_point_inside_face(face, test_point, xy_tol):
    """Verifica via face.Project(test_point) se a projeção cai dentro dos limites da face."""
    proj = face.Project(test_point)
    if proj is None:
        return False

    dx = proj.XYZPoint.X - test_point.X
    dy = proj.XYZPoint.Y - test_point.Y
    if math.sqrt(dx * dx + dy * dy) > xy_tol:
        return False

    try:
        return face.IsInside(proj.UVPoint)
    except Exception:
        return True


def get_outward_normal_xy(face, mid_point, dir_xy, centroid_xy):
    """Determina o vetor unitário normal à aresta no plano XY apontando para fora da laje."""
    normal_a = DB.XYZ(-dir_xy.Y, dir_xy.X, 0.0)
    normal_b = DB.XYZ(dir_xy.Y, -dir_xy.X, 0.0)

    for eps in (0.02, 0.002):
        test_a = mid_point + normal_a.Multiply(eps)
        test_b = mid_point + normal_b.Multiply(eps)

        inside_a = is_point_inside_face(face, test_a, eps * 0.5)
        inside_b = is_point_inside_face(face, test_b, eps * 0.5)

        if not inside_a and inside_b:
            return normal_a
        if not inside_b and inside_a:
            return normal_b

    away = DB.XYZ(mid_point.X - centroid_xy.X, mid_point.Y - centroid_xy.Y, 0.0)
    if away.DotProduct(normal_a) >= 0.0:
        return normal_a
    return normal_b


def create_linear_edge_dimension(
    doc, active_view, top_face, edge, line_curve, offset_internal, linear_dim_type, short_tol, centroid_xy
):
    """Cria cota linear alinhada à aresta reta deslocada para o lado externo da laje."""
    ref_start = edge.GetEndPointReference(0)
    ref_end = edge.GetEndPointReference(1)
    if ref_start is None or ref_end is None:
        return None

    p0 = line_curve.GetEndPoint(0)
    p1 = line_curve.GetEndPoint(1)

    dx = p1.X - p0.X
    dy = p1.Y - p0.Y
    len_xy = math.sqrt(dx * dx + dy * dy)
    if len_xy < short_tol:
        return None

    dir_xy = DB.XYZ(dx / len_xy, dy / len_xy, 0.0)
    mid_point = line_curve.Evaluate(0.5, True)
    outward_normal = get_outward_normal_xy(top_face, mid_point, dir_xy, centroid_xy)

    z_plane = active_view.Origin.Z
    offset_vec = outward_normal.Multiply(offset_internal)
    dim_p0 = DB.XYZ(p0.X, p0.Y, z_plane) + offset_vec
    dim_p1 = DB.XYZ(p1.X, p1.Y, z_plane) + offset_vec
    offset_line = DB.Line.CreateBound(dim_p0, dim_p1)

    ref_array = DB.ReferenceArray()
    ref_array.Append(ref_start)
    ref_array.Append(ref_end)

    return doc.Create.NewDimension(active_view, offset_line, ref_array, linear_dim_type)


def create_radial_edge_dimension(doc, active_view, edge, arc_curve, radial_dim_type):
    """Cria cota radial para uma aresta curva (Arc) da laje."""
    arc_ref = edge.Reference
    if arc_ref is None:
        return None

    point_on_arc = arc_curve.Evaluate(0.5, True)

    if hasattr(doc.Create, "NewRadialDimension"):
        return doc.Create.NewRadialDimension(
            active_view, arc_ref, point_on_arc, radial_dim_type
        )

    if hasattr(DB, "RadialDimension"):
        rad_dim = DB.RadialDimension.Create(doc, active_view, arc_ref, False)
        if rad_dim is not None and radial_dim_type is not None:
            if rad_dim.GetTypeId() != radial_dim_type.Id:
                rad_dim.ChangeTypeId(radial_dim_type.Id)
        return rad_dim

    return None


def dimension_floor_perimeter(
    doc, active_view, floor, offset_internal, linear_dim_type, radial_dim_type, short_tol
):
    """Cota todas as arestas válidas do perímetro da face superior de uma laje."""
    top_face = find_top_planar_face(floor, active_view)
    if top_face is None:
        return 0

    centroid_xy = compute_face_centroid_xy(top_face)
    floor_created = 0

    for edge_loop in top_face.EdgeLoops:
        for edge in edge_loop:
            try:
                curve = edge.AsCurve()
                if curve is None or curve.Length < short_tol:
                    continue

                if isinstance(curve, DB.Line):
                    dim = create_linear_edge_dimension(
                        doc,
                        active_view,
                        top_face,
                        edge,
                        curve,
                        offset_internal,
                        linear_dim_type,
                        short_tol,
                        centroid_xy
                    )
                    if dim is not None:
                        floor_created += 1
                elif isinstance(curve, DB.Arc):
                    dim = create_radial_edge_dimension(
                        doc,
                        active_view,
                        edge,
                        curve,
                        radial_dim_type
                    )
                    if dim is not None:
                        floor_created += 1
            except Exception:
                # Falha pontual em uma aresta não interrompe as demais
                continue

    return floor_created


def main():
    uidoc = revit.uidoc
    doc = revit.doc
    if uidoc is None or doc is None:
        forms.alert("Nenhum documento ativo encontrado no Revit.", title=TITLE)
        return

    active_view = doc.ActiveView
    if active_view is None or not isinstance(active_view, DB.ViewPlan) or active_view.IsTemplate:
        forms.alert(
            "A vista ativa deve ser uma vista de planta (ViewPlan) para cotar o perímetro de lajes.",
            title=TITLE
        )
        return

    floors = get_selected_or_pick_floors(uidoc, doc)
    if not floors:
        return

    linear_labels, linear_map = collect_dimension_types(doc, DB.DimensionStyleType.Linear)
    if not linear_labels:
        forms.alert(
            "Nenhum estilo de cota linear (DimensionStyleType.Linear) foi encontrado no projeto.",
            title=TITLE
        )
        return

    radial_labels, radial_map = collect_dimension_types(doc, DB.DimensionStyleType.Radial)

    dialog = CotarLajeWindow("ui.xaml", len(floors), linear_labels, radial_labels)
    dialog.show_dialog()
    if not dialog.confirmed:
        return

    linear_dim_type = linear_map[dialog.selected_linear_label]
    radial_dim_type = (
        radial_map.get(dialog.selected_radial_label)
        if dialog.selected_radial_label
        else None
    )
    offset_internal = DB.UnitUtils.ConvertToInternalUnits(
        dialog.offset_meters,
        DB.UnitTypeId.Meters
    )
    short_tol = doc.Application.ShortCurveTolerance
    total_created = 0

    with revit.Transaction("Cotar Perímetro de Lajes"):
        for floor in floors:
            try:
                total_created += dimension_floor_perimeter(
                    doc,
                    active_view,
                    floor,
                    offset_internal,
                    linear_dim_type,
                    radial_dim_type,
                    short_tol
                )
            except Exception:
                # Falha em uma laje específica não interrompe o processamento das demais
                continue

    if total_created == 0:
        forms.alert(
            "Nenhuma cota pôde ser criada para as lajes selecionadas nesta vista.",
            title=TITLE
        )


if __name__ == "__main__":
    main()
