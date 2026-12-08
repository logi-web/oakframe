"""Display meshes of the cut timbers for the viewport. Kernel-only: the API never touches compas."""
from .shims import mortise_start_depth, tenon_trim


def member_mesh(beam):
    """Triangles and outline edges of the beam's solid with all its joinery cut, in model mm."""
    tenon_trim.install()  # without the shims the drawn solid is missing tenons and misplaces mortises (C40)
    mortise_start_depth.install()
    mesh, outlines = beam.geometry.to_tesselation()  # computing the geometry fills debug_info (C40)
    vertices, faces = mesh.to_vertices_and_faces()
    return {
        "positions": [c for v in vertices for c in v],
        "triangles": [i for f in faces for i in f],
        "edges": [[c for p in line.points for c in p] for line in outlines],
        "failures": [str(e) for e in beam.debug_info],  # a cut that failed is missing from the mesh: show red
    }
