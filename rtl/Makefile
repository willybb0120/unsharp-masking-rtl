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

tb_line_buffer:
	$(IV) -o $(B)/lb tb/tb_line_buffer.v line_buffer.v && vvp $(B)/lb

tb_window_gen:
	$(IV) -o $(B)/wg tb/tb_window_gen.v window_gen.v line_buffer.v && vvp $(B)/wg

tb_usm_top:
	$(IV) -o $(B)/top tb/tb_usm_top.v usm_top.v window_gen.v line_buffer.v usm_pixel.v gaussian_blur.v unsharp_core.v && vvp $(B)/top

tb_frame:
	$(IV) -o $(B)/frame tb/tb_frame.v usm_top.v window_gen.v line_buffer.v usm_pixel.v gaussian_blur.v unsharp_core.v && vvp $(B)/frame

tb_robust:
	$(IV) -o $(B)/robust tb/tb_robust.v usm_top.v window_gen.v line_buffer.v usm_pixel.v gaussian_blur.v unsharp_core.v && vvp $(B)/robust
