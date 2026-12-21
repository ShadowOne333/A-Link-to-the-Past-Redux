;****************************************************************
;	Original Flashing
;****************************************************************
; Redux uses the softer flashing of the Virtual Console release, made for players with
; photosensitivity (code/fixes/vc_patches.asm). This patch puts back the flashing and the
; three dungeon colors of the original game.
;
; WARNING: The original flashes are strong and fast, and may be harmful to people with
; photosensitive epilepsy.

;----------------------------------------
; Ether Medallion: original length of the last two animation states (fast lightning flashes)
org $07A50D	; 0x03A50D
	dw $0303	; Redux has $1818

;----------------------------------------
; Title screen: full intensity red, green and blue tints while the sword drops
org $0CFE6E	; 0x067E6E
	lda #$151F	; Redux has #$1511

;----------------------------------------
; Flash strength: +14 per color channel (Redux has +2). Used by Ether's lightning, among others
org $0ED804	; 0x075804
	adc #$000E	; Redux has #$0002
org $0ED817	; 0x075817
	adc #$01C0	; Redux has #$0040
org $0ED82A	; 0x07582A
	adc #$3800	; Redux has #$0800

;----------------------------------------
; The strong flash shows the hidden floor in Ganon's Tower (rooms 09C and 09D) by itself, as in
; the original game, so the jump to EtherFlash_ShowFloor is not needed
org $0ED7F7	; 0x0757F7
	sta.l $7EC500	; Redux has JML EtherFlash_ShowFloor

;----------------------------------------
; Original dungeon background colors (low bytes)
org $1BE03C	; 0x0DE03C
	db $72		; Redux has $70
org $1BE03E	; 0x0DE03E
	db $9C		; Redux has $95
org $1BE040	; 0x0DE040
	db $FF		; Redux has $57
;----------------------------------------
