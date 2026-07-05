IV = iverilog -g2012
B  = build

$(shell mkdir -p $(B))

tb_gaussian_blur:
	$(IV) -o $(B)/gb tb/tb_gaussian_blur.v gaussian_blur.v && vvp $(B)/gb

tb_unsharp_core:
	$(IV) -o $(B)/uc tb/tb_unsharp_core.v unsharp_core.v && vvp $(B)/uc

tb_usm_pixel:
	$(IV) -o $(B)/up tb/tb_usm_pixel.v usm_pixel.v gaussian_blur.v unsharp_core.v && vvp $(B)/up

tb_vectors:
	$(IV) -o $(B)/vec tb/tb_usm_pixel_vectors.v usm_pixel.v gaussian_blur.v unsharp_core.v && vvp $(B)/vec
