"""Turns noisy frame-by-frame confidences into one clear "this is a bottle"."""


class BottleGate:
    """Says yes once per object, after `frames` frames in a row above `threshold`.

    It re-arms only after `frames` frames in a row below the threshold (object gone).
    """

    def __init__(self, threshold=0.70, frames=5):
        self.threshold, self.frames = threshold, frames
        self.above = self.below = 0
        self.armed = True
        self.lowest = 1.0

    def update(self, confidence):
        """Give the best confidence of one frame. Returns a percentage to send, or None."""
        if confidence >= self.threshold:
            self.above, self.below = self.above + 1, 0
            if self.above > 0:
                self.lowest = min(self.lowest, confidence)
        else:
            self.above, self.below, self.lowest = 0, self.below + 1, 1.0
            if self.below >= self.frames:
                self.armed = True
        if self.armed and self.above >= self.frames:
            self.armed = False
            return int(self.lowest * 100)      # the weakest of the frames, to stay careful
        return None

    def refused(self, wait=60):
        """The Arduino said no: allow one more try after `wait` frames (about 2 s at 30 fps)."""
        self.armed, self.above, self.lowest = True, -wait, 1.0
