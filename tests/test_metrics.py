import numpy as np

from video_watermark.final_watermark import calc_nc, calc_psnr


def test_psnr_is_infinite_for_identical_images():
    image = np.zeros((8, 8, 3), dtype=np.uint8)
    assert calc_psnr(image, image) == float("inf")


def test_nc_is_binary_match_rate():
    original = np.array([[0, 255], [0, 255]], dtype=np.uint8)
    extracted = np.array([[0, 255], [255, 255]], dtype=np.uint8)
    assert calc_nc(original, extracted) == 0.75
