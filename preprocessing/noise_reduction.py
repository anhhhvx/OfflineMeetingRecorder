# """Optional FFT denoising. Preserve sample count and time origin."""
# from preprocessing.audio_converter import transcode


# def reduce_noise(source, output, reduction_db=10, noise_floor_db=-40):
#     if not 0.01 <= reduction_db <= 97 or not -80 <= noise_floor_db <= -20:
#         raise ValueError("Invalid afftdn parameters")
#     audio_filter = f"afftdn=nr={reduction_db}:nf={noise_floor_db}:tn=1"
#     return transcode(source, output, ["-af", audio_filter, "-c:a", "pcm_s16le"])
