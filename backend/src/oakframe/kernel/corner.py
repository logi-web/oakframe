"""Corner post tenon through lap (GLOSSARY): one joint over P1, B1, B2.

compas allows one joint per element pair (model.py:400-403) and CompositeJoint gets this node wrong
(phase 0 §3), so the node is a single three-member Joint. It reuses compas's own LLapJoint and
TTenonMortiseJoint as helpers for the lap, end cuts, extensions and the tenon, and records every
feature in self.features (C77). Sizes are joint parameters; the Model B fixture passes FIXTURE ONLY values.
Assumes a vertical post under horizontal plates (world Z up).
"""
from compas_timber.connections import LLapJoint, TTenonMortiseJoint
from compas_timber.connections.joint import Joint
from compas_timber.errors import BeamJoiningError
from compas_timber.fabrication import Mortise, TenonShapeType


def _z_range(beam):
    """(bed z, top z) of a horizontal beam whose section has a vertical side."""
    zs = [f.point[2] for f in beam.ref_sides[:4] if abs(f.normal[2]) > 0.999]
    if len(zs) != 2:
        raise ValueError("plate must be horizontal with vertical sides")
    return min(zs), max(zs)


class CornerTenonThroughLap(Joint):
    MIN_ELEMENT_COUNT = 3
    MAX_ELEMENT_COUNT = 3

    @property
    def __data__(self):
        data = super().__data__
        data.update(top_plate=self.top_plate, tenon_fraction=self.tenon_fraction, tenon_into_top=self.tenon_into_top)
        return data

    def __init__(self, post=None, plate_a=None, plate_b=None, top_plate="b", tenon_fraction=1 / 3, tenon_into_top=0.5, **kwargs):
        """top_plate: "a" or "b", the plate that sits on top (C44: the caller resolves carpenter override / long wall / front).
        tenon_fraction: tenon side as a fraction of the post width (square, centred), 0 < f < 1.
        tenon_into_top: how far the tenon enters the top plate's remaining wood, as a fraction of it, 0 < f < 1."""
        if top_plate not in ("a", "b"):
            raise ValueError(f"top_plate must be 'a' or 'b', got {top_plate!r}")
        if not (0 < tenon_fraction < 1 and 0 < tenon_into_top < 1):
            raise ValueError("tenon_fraction and tenon_into_top must be between 0 and 1")
        super().__init__(elements=(post, plate_a, plate_b), **kwargs)
        self.top_plate = top_plate
        self.tenon_fraction = tenon_fraction
        self.tenon_into_top = tenon_into_top
        self._helpers = None

    def _set_unset_attributes(self):
        self._helpers = None

    def _make_helpers(self):
        post, a, b = self.elements
        # the shape this joint is written for; anything else is refused, not exported (phase 4 review finding 4)
        if abs(post.centerline.direction[2]) < 0.99999:  # within ~0.25 degrees of plumb
            raise BeamJoiningError(self.elements, self, debug_info="the post must be vertical")
        da, db = a.centerline.direction, b.centerline.direction
        if abs(da[2]) > 1e-5 or abs(db[2]) > 1e-5:
            raise BeamJoiningError(self.elements, self, debug_info="both plates must be level")
        if abs(da[0] * db[0] + da[1] * db[1]) > 1e-5:
            raise BeamJoiningError(self.elements, self, debug_info="the plates must meet square")
        lap = LLapJoint(a, b)
        # LLapJoint picks the lapped face from a.direction x b.direction (phase 0.5 F1): set it from the choice instead.
        a_lapped_from_top = a.ref_sides[lap.ref_side_index_a].normal[2] > 0
        if a_lapped_from_top != (self.top_plate == "b"):
            lap = LLapJoint(a, b, flip_lap_side=True)
        lower, upper = (b, a) if self.top_plate == "a" else (a, b)
        lower_bed, lower_top = _z_range(lower)
        upper_bed, upper_top = _z_range(upper)
        if upper_top < lower_top or upper_bed < lower_bed:
            raise BeamJoiningError(self.elements, self, debug_info="the top plate must not sit lower than the other plate")
        lap_z = (lower_bed + upper_top) / 2  # compas: half way across both plates' span (lap_joint.py:121-126; measured)
        upper_left = upper_top - lap_z  # wood the top plate keeps at the lap
        size = post.width * self.tenon_fraction
        tenon_top = lap_z + upper_left * self.tenon_into_top
        # start_y and start_depth are offsets from centred: from_plane_and_beam centres the tenon itself (tenon.py:398-399, 467-476)
        tenon = TTenonMortiseJoint(post, lower, start_y=0.0, start_depth=0.0, rotation=0.0,
                                   length=size, width=size, height=tenon_top - lower_bed,
                                   tenon_shape=TenonShapeType.SQUARE)
        tenon._set_unset_attributes()
        self._helpers = dict(lap=lap, tenon=tenon, lower=lower, upper=upper, lower_bed=lower_bed,
                             upper_bed=upper_bed, upper_top=upper_top, lap_z=lap_z, tenon_top=tenon_top)

    def add_extensions(self):
        self._make_helpers()
        self._helpers["lap"].add_extensions()
        self._helpers["tenon"].add_extensions()

    def clear_extensions(self):
        super().clear_extensions()
        if self._helpers:  # the helpers key their extensions by their own guid
            self._helpers["lap"].clear_extensions()
            self._helpers["tenon"].clear_extensions()

    def add_features(self):
        h = self._helpers
        if h is None:  # add_extensions failed or never ran; process_joinery still calls us
            raise BeamJoiningError(self.elements, self, debug_info="no extensions: the joint could not be set up")
        lap, tenon, lower, upper = h["lap"], h["tenon"], h["lower"], h["upper"]
        lap.add_features()  # lap + end cut on each plate, added to the plates by the helper
        self.features = list(lap.features)  # recorded at once, so a failure below still lets clear_features remove them
        lower_lap = next(f for f in lap.features if f in lower.features and f.PROCESSING_NAME == "Lap").unproxified()
        if abs(lower_lap.depth - (_z_range(lower)[1] - h["lap_z"])) > 1e-6:
            raise BeamJoiningError(self.elements, self, debug_info="lap plane is not where the tenon assumes it")
        post = self.elements[0]
        t = tenon._create_tenon_feature()
        frame = t.frame_from_params_and_beam(post)
        common = dict(length=t.length, width=t.width, shape=t.shape, shape_radius=t.shape_radius)
        m_lower = Mortise.from_frame_and_beam(frame, lower, start_depth=0.0, depth=h["lap_z"] - h["lower_bed"],
                                              ref_side_index=tenon.cross_beam_ref_side_index, **common)
        upper_bed_side = min(range(4), key=lambda i: upper.ref_sides[i].normal[2])
        m_upper = Mortise.from_frame_and_beam(frame, upper, start_depth=h["lap_z"] - h["upper_bed"], depth=h["tenon_top"] - h["lap_z"],
                                              ref_side_index=upper_bed_side, **common)
        post.add_features([t])
        lower.add_features([m_lower])
        upper.add_features([m_upper])
        self.features += [t, m_lower, m_upper]
