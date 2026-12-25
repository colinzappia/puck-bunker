"""Optional CPU PARSeq reader for licensed, compatible state dictionaries."""
import string


def combine(observations):
    # Multiple views of one frame provide at most one vote. Require an explicit
    # end token. Do not silently truncate longer numbers or strip letters.
    result = {}
    for label, probability in observations:
        if label.isascii() and label.isdigit() and len(label) <= 2:
            result[label] = max(result.get(label, 0), probability)
    return result


class JerseyReader:
    def __init__(self, weights):
        import torch
        from torchvision import transforms as T
        from strhub.data.utils import Tokenizer
        from strhub.models.parseq.model import PARSeq

        self.tokens = Tokenizer(string.digits + string.ascii_letters + string.punctuation)
        self.model = PARSeq(97, 25, [32,128], [4,8], 384, 6, 4, 12, 12, 4, 1, True, 1, .1)
        self.model.load_state_dict(torch.load(weights, map_location='cpu', weights_only=True))
        self.model.eval()
        self.transform = T.Compose([
            T.Resize((32,128), interpolation=T.InterpolationMode.BICUBIC),
            T.ToTensor(), T.Normalize(.5,.5)])
        self.close_reader = None

    def jersey(self, image):
        import torch
        from PIL import Image
        h,w = image.shape[:2]
        if h >= 350:
            from identity import recognize
            if self.close_reader is None:
                import easyocr
                self.close_reader = easyocr.Reader(['en'], gpu=False)
            return recognize(self.close_reader, image)
        if h < 60:
            return {}
        rgb = Image.fromarray(image[:,:,::-1])
        crops = [(0,0,w,int(.5*h)), (0,0,w,int(.4*h)),
                 (int(.12*w),int(.06*h),int(.88*w),int(.5*h))]
        batch = torch.stack([self.transform(rgb.crop(box)) for box in crops])
        with torch.inference_mode():
            logits = self.model(self.tokens, batch, max_length=2)
            # Use the full vocabulary denominator, including non-number classes.
            probs = logits.softmax(-1)
            labels, scores = self.tokens.decode(probs)
            return combine((label, score.prod().item())
                           for label,score in zip(labels,scores)
                           if len(score)==len(label)+1 and score.prod().item() >= .90)
