from dangoo.contrib.gis.gdal.error import GDALException
from dangoo.contrib.gis.ptr import CPointerBase


class GDALBase(CPointerBase):
    null_ptr_exception_class = GDALException
