ACL_AVAILABLE = False
try:
    import acl
    ACL_AVAILABLE = True
except ImportError:
    # ACL module is not available
    pass

import numpy as np

class AscendRecognizer:
    def __init__(self, model_path):
        if not ACL_AVAILABLE:
            raise ImportError(
                "The 'acl' module is not available. Please install the CANN (Compute Architecture for Neural Networks) "
                "toolkit to use the Ascend platform features. You can download it from the Huawei Ascend website."
            )
        
        self.model_path = model_path
        self.device_id = 0
        self.context = None
        self.stream = None
        self.model_id = None
        self.model_desc = None
        self.input_dataset = None
        self.output_dataset = None

    def initialize(self):
        """
        Initializes the Ascend device and creates a context.
        """
        ret = acl.init()
        if ret != acl.ACL_SUCCESS:
            raise RuntimeError(f"acl.init failed: {ret}")

        ret = acl.rt.set_device(self.device_id)
        if ret != acl.ACL_SUCCESS:
            raise RuntimeError(f"acl.rt.set_device failed: {ret}")

        self.context, ret = acl.rt.create_context(self.device_id)
        if ret != acl.ACL_SUCCESS:
            raise RuntimeError(f"acl.rt.create_context failed: {ret}")

        self.stream, ret = acl.rt.create_stream()
        if ret != acl.ACL_SUCCESS:
            raise RuntimeError(f"acl.rt.create_stream failed: {ret}")

        self.model_id, ret = acl.mdl.load_from_file(self.model_path)
        if ret != acl.ACL_SUCCESS:
            raise RuntimeError(f"acl.mdl.load_from_file failed: {ret}")

        self.model_desc = acl.mdl.create_desc()
        ret = acl.mdl.get_desc(self.model_desc, self.model_id)
        if ret != acl.ACL_SUCCESS:
            raise RuntimeError(f"acl.mdl.get_desc failed: {ret}")

    def __del__(self):
        """
        Destructor to clean up Ascend resources.
        """
        if not ACL_AVAILABLE:
            return
            
        if self.model_id:
            acl.mdl.unload(self.model_id)
        if self.model_desc:
            acl.mdl.destroy_desc(self.model_desc)
        if self.stream:
            acl.rt.destroy_stream(self.stream)
        if self.context:
            acl.rt.destroy_context(self.context)
        acl.rt.reset_device(self.device_id)
        acl.finalize()

    def _prepare_input(self, face_encodings):
        """
        Prepares the input dataset for the model.
        """
        self.input_dataset = acl.mdl.create_dataset()
        num_inputs = acl.mdl.get_num_inputs(self.model_desc)
        for i in range(num_inputs):
            input_size = acl.mdl.get_input_size_by_index(self.model_desc, i)
            buffer, ret = acl.rt.malloc(input_size, acl.ACL_MEM_MALLOC_HUGE_FIRST)
            if ret != acl.ACL_SUCCESS:
                raise RuntimeError(f"acl.rt.malloc failed: {ret}")

            # For simplicity, assuming the input is a flat numpy array
            np.copyto(np.frombuffer(buffer, dtype=np.float32), face_encodings.astype(np.float32))

            data_buffer = acl.create_data_buffer(buffer, input_size)
            acl.mdl.add_dataset_buffer(self.input_dataset, data_buffer)

    def _prepare_output(self):
        """
        Prepares the output dataset for the model.
        """
        self.output_dataset = acl.mdl.create_dataset()
        num_outputs = acl.mdl.get_num_outputs(self.model_desc)
        for i in range(num_outputs):
            output_size = acl.mdl.get_output_size_by_index(self.model_desc, i)
            buffer, ret = acl.rt.malloc(output_size, acl.ACL_MEM_MALLOC_HUGE_FIRST)
            if ret != acl.ACL_SUCCESS:
                raise RuntimeError(f"acl.rt.malloc failed: {ret}")
            data_buffer = acl.create_data_buffer(buffer, output_size)
            acl.mdl.add_dataset_buffer(self.output_dataset, data_buffer)

    def recognize(self, face_encodings):
        """
        Performs face recognition using the Ascend NPU.
        """
        self._prepare_input(face_encodings)
        self._prepare_output()

        ret = acl.mdl.execute(self.model_id, self.input_dataset, self.output_dataset)
        if ret != acl.ACL_SUCCESS:
            raise RuntimeError(f"acl.mdl.execute failed: {ret}")

        # Process the output
        results = []
        for i in range(acl.mdl.get_num_outputs(self.model_desc)):
            data_buffer = acl.mdl.get_dataset_buffer(self.output_dataset, i)
            buffer_addr = acl.get_data_buffer_addr(data_buffer)
            buffer_size = acl.get_data_buffer_size(data_buffer)
            output_data = np.zeros(buffer_size, dtype=np.byte)
            ret = acl.rt.memcpy(output_data.ctypes.data, buffer_size, buffer_addr, buffer_size, acl.ACL_MEMCPY_DEVICE_TO_HOST)
            if ret != acl.ACL_SUCCESS:
                raise RuntimeError(f"acl.rt.memcpy failed: {ret}")
            results.append(output_data)

        return results