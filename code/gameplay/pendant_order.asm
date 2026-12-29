;*****************************************************************
;	Pendant order (Retranslation only):
;	Desert Palace gives the red Pendant of Power,
;	Tower of Hera gives the blue Pendant of Wisdom.
;
; Vanilla gives the blue pendant (item $39, prize 2) in the Desert Palace
; and the red one (item $38, prize 3) in the Tower of Hera. Redux names
; blue "Wisdom" and red "Power", so the two dungeons swap pendants here.
;
; Save compatibility: each dungeon keeps its own pendant bit in $7EF374
; (Desert $02, Hera $01). Instead the pendant items swap bits, and the
; pause menu and world map swap the colors they show for each bit, so
; saves made before this patch keep their progress.
; Item names and item texts follow the pendant item and need no change.
;*****************************************************************

;----------------------------------------
; Prize that falls after the boss, indexed by dungeon ($040C / 2)
org $01C6FF	; 0x00C6FF, Desert Palace
	db $03		; Red pendant (item $38), originally $02 (blue, item $39)
org $01C706	; 0x00C706, Tower of Hera
	db $02		; Blue pendant (item $39), originally $03 (red, item $38)

;----------------------------------------
; Pendant bit set when the item is received (LDX #imm : CPY #item)
org $098672	; 0x048672, red pendant (item $38)
	db $02		; Desert Palace bit, originally $01
org $098678	; 0x048678, blue pendant (item $39)
	db $01		; Tower of Hera bit, originally $02

;----------------------------------------
; Pause menu: tiles drawn for each pendant bit
org $0DEA24	; 0x06EA24, bit $01 (Tower of Hera)
	dw $F8E1	; Blue pendant tiles, originally $F8D1 (red)
org $0DEA3E	; 0x06EA3E, bit $02 (Desert Palace)
	dw $F8D1	; Red pendant tiles, originally $F8E1 (blue)

;----------------------------------------
; World map pendant markers while collecting the pendants ($7EF3C7 = 3)
org $0ABEF8	; 0x053EF8, Tower of Hera marker
	db $34		; Blue palette, originally $32 (red)
org $0ABF0A	; 0x053F0A, Desert Palace marker
	db $32		; Red palette, originally $34 (blue)
