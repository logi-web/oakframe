"""Corner post tenon through lap (GLOSSARY): one joint over P1, B1, B2.

compas allows one joint per element pair (model.py:400-403) and CompositeJoint gets this node wrong
(phase 0 §3), so the node is a single three-member Joint. It reuses compas's own LLapJoint and
TTenonMortiseJoint as helpers for the lap, end cuts, extensions and the tenon, and records every
feature in self.features (C77). Sizes are joint parameters; the Model B fixture passes FIXTURE ONLY values.
"""
from compas_timber.connections import LLapJoint, TTenonMortiseJoint
from compas_timber.connections.joint import Joint
from compas_timber.fabrication import Mortise, TenonShapeType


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
        tenon_fraction: tenon side as a fraction of the post width (square, centred).
        tenon_into_top: how far the tenon enters the top plate's remaining half, as a fraction of it."""
        super().__init__(elements=(post, plate_a, plate_b), **kwargs)
        self.top_plate = top_plate
        self.tenon_fraction = tenon_fraction
        self.tenon_into_top = tenon_into_top
        self._helpers = None

    def _set_unset_attributes(self):
        self._helpers = None

    def _make_helpers(self):
        post, a, b = self.elements
        lap = LLapJoint(a, b)
        # LLapJoint picks the lapped face from a.direction x b.direction (phase 0.5 F1): set it from the choice instead.
        a_lapped_from_top = a.ref_sides[lap.ref_side_index_a].normal[2] > 0
        if a_lapped_from_top != (self.top_plate == "b"):
            lap = LLapJoint(a, b, flip_lap_side=True)
        lower = b if self.top_plate == "a" else a
        upper = a if lower is b else b
        size = post.width * self.tenon_fraction
        half = upper.height / 2  # cut_plane_bias 0.5: each plate keeps half its depth at the lap
        # start_y and start_depth are offsets from centred: from_plane_and_beam centres the tenon itself (tenon.py:398-399, 467-472)
        tenon = TTenonMortiseJoint(post, lower, start_y=0.0, start_depth=0.0, rotation=0.0,
                                   length=size, width=size, height=lower.height / 2 + half * self.tenon_into_top,
                                   tenon_shape=TenonShapeType.SQUARE)
        tenon._set_unset_attributes()
        self._helpers = (lap, tenon, lower, upper, half)

    def add_extensions(self):
        self._make_helpers()
        lap, tenon = self._helpers[:2]
        lap.add_extensions()
        tenon.add_extensions()

    def clear_extensions(self):
        super().clear_extensions()
        if self._helpers:  # the helpers key their extensions by their own guid
            for h in self._helpers[:2]:
                h.clear_extensions()

    def add_features(self):
        lap, tenon, lower, upper, half = self._helpers
        lap.add_features()  # lap + end cut on each plate, added to the plates by the helper
        post = self.elements[0]
        t = tenon._create_tenon_feature()
        frame = t.frame_from_params_and_beam(post)
        common = dict(length=t.length, width=t.width, shape=t.shape, shape_radius=t.shape_radius)
        m_lower = Mortise.from_frame_and_beam(frame, lower, start_depth=0.0, depth=lower.height / 2,
                                              ref_side_index=tenon.cross_beam_ref_side_index, **common)
        upper_bed = min(range(4), key=lambda i: upper.ref_sides[i].normal[2])
        m_upper = Mortise.from_frame_and_beam(frame, upper, start_depth=lower.height / 2, depth=t.height - lower.height / 2,
                                              ref_side_index=upper_bed, **common)
        post.add_features([t])
        lower.add_features([m_lower])
        upper.add_features([m_upper])
        self.features = list(lap.features) + [t, m_lower, m_upper]
