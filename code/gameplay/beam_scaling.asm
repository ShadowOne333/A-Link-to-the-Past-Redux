;*****************************************************************
;	Sword beam power scales with the sword
;
; Vanilla reads every ancilla's damage class from the table at
; $06EC7E (indexed by ancilla type). The sword beam (ancilla $0C)
; is always class $01, the Fighter's Sword power.
; Here the beam's class follows the sword Link holds:
;	Master Sword   (sword 2) -> class $01 (vanilla beam)
;	Tempered Sword (sword 3) -> class $02
;	Golden Sword   (sword 4) -> class $03
;*****************************************************************

%fseek($06ECBE)		; 0x036CBE, originally TAX : LDA $06EC7E,X
	jsl BeamScaling_GetDamageClass
	nop
	plx			; Unchanged vanilla PLX at $06ECC3

%fseek($3D8000)		; 0x1E8000, free space in the expanded ROM
BeamScaling_GetDamageClass:
; In: A = ancilla type (8-bit A and X). Out: A = damage class.
	tax
	lda.l $06EC7E|!rombank,x
	cpx #$0C : bne .done	; Not the sword beam: table value
	lda.l $7EF359 : dec	; Sword level - 1
	beq .one		; No sword 1 beam, but stay safe
	cmp #$04 : bcc .done	; Sword 2-4 -> class 1-3
.one
	lda #$01
.done
	rtl
