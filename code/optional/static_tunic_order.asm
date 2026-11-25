;*****************************************************************
; 	Restore the original Tunic order
;*****************************************************************
; Red and Blue Tunics are now always in their pre-determined locations despite what order the player gets them in
;----------------------------------------
; Original address at $01EAD8 (0x00EAD8), (should be included in map_layouts.ips)
org $01EA69	; Originally 0x00EA69 with map changes, it can be 0x00EAD8 without map changes, verify in case the Tunics are wrong
; Changes the Ganon's Tower chest back to the Red Tunic
	db $23

; Original address at $07B54A (0x03B54A)
; Changes the item received in the Ice Palace back to the Blue Tunic
org $07B54A	; 0x03B54A
	db $FF

;----------------------------------------
