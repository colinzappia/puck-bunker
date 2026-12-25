import unittest
from unittest.mock import Mock, patch
from broadcast import Numbers


class OCRDevice(unittest.TestCase):
    def test_requested_provider_and_fallback(self):
        runtime = Mock()
        runtime.get_available_providers.return_value = ['CUDAExecutionProvider', 'CPUExecutionProvider']
        session = runtime.InferenceSession.return_value
        session.get_inputs.return_value = [Mock()]
        session.get_modelmeta.return_value.custom_metadata_map = {'character': '1'}
        with patch.dict('sys.modules', onnxruntime=runtime):
            for device, provider in [('cpu', 'CPUExecutionProvider'), ('cuda', 'CUDAExecutionProvider')]:
                session.get_providers.return_value = [provider]
                Numbers('test.onnx', device)
                self.assertEqual(runtime.InferenceSession.call_args.kwargs['providers'], [provider])
            session.get_providers.return_value = ['CPUExecutionProvider']
            with self.assertRaises(RuntimeError):
                Numbers('test.onnx', 'cuda')
            runtime.get_available_providers.return_value = ['CPUExecutionProvider']
            with self.assertRaises(ValueError):
                Numbers('test.onnx', 'cuda')
