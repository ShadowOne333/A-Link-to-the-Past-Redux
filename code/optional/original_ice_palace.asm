;*****************************************************************
; 	Restore the original Ice Palace layout
;*****************************************************************
; Redux changes two Ice Palace rooms to resemble the GBA version (rooms 09E and 0BE in ZScream).
; This patch puts both rooms back the way they are in the original game, along with the puzzle
; that links them: push the block into the hole in room 09E, then follow it down to room 0BE.
;
; It also puts back the two recovery hearts Redux took out of pots in room 09F.
;
; Only these three rooms change. Every other map change in Redux is kept, and so are the fixes
; for Kholdstare (the boss), which are code and don't touch the room data.
;
; NOTE: map_layouts.ips must be applied first (the build scripts do this). The asserts below
; check that the Redux room data is where this patch expects it, and stop the build if not.
;----------------------------------------

;----------------------------------------
; Room 09E: original object and door data (129 bytes, 6 more than Redux's copy has room for).
; It goes in expanded ROM bank $27 (0x138000), which no part of Redux or its other patches
; uses: it is empty in every build variant.
;----------------------------------------
assert read3($1F81DA) == $1FBC5E	; Redux room 09E object pointer
assert read3($1F859A) == $1FBCCF	; Redux room 09E door pointer
assert read1($278000) == $00		; Target space must be empty

org $1F81DA	; 0x0F81DA, room 09E object pointer
	dl ice_palace_room_09E
org $1F859A	; 0x0F859A, room 09E door pointer
	dl ice_palace_room_09E_doors

org $278000	; 0x138000
ice_palace_room_09E:
	db $81,$00
	db $FE,$E1,$39,$9D,$92,$FF,$D0,$90,$3A,$38,$92,$B6,$08,$AA,$90
	db $B0,$9E,$93,$B0,$D7,$93,$A9,$AE,$5D,$A9,$CA,$5D,$A8,$BA,$92
	db $D0,$BA,$92,$B0,$B8,$5E,$C8,$C0,$5E,$B8,$B8,$A4,$FD,$AB,$02
	db $FD,$6B,$06,$58,$A2,$62,$FD,$69,$02,$FD,$AC,$83,$FD,$6C,$87
	db $58,$DA,$62,$FD,$6E,$83,$40,$A4,$88,$40,$C6,$88,$30,$9E,$88
	db $31,$C4,$88,$19,$A0,$FB,$68,$91,$C0,$68,$D9,$C0,$B0,$1D,$88
	db $C8,$1D,$88,$B1,$38,$92,$C9,$38,$92,$A0,$30,$A4,$D0,$30,$A4
	db $94,$41,$5D,$D0,$41,$5D
	db $FF,$FF,$FF,$FF
	db $F0,$FF
ice_palace_room_09E_doors:
	db $20,$22,$80,$1E,$82,$00,$83,$00
	db $FF,$FF
.end:
assert ice_palace_room_09E_doors_end == $278081	; 129 bytes

;----------------------------------------
; Room 0BE: original object and door data (73 bytes), written over Redux's copy (91 bytes)
;----------------------------------------
assert read3($1F823A) == $1FD28B	; Redux room 0BE object pointer
assert read3($1F85FA) == $1FD2DE	; Redux room 0BE door pointer
assert read2($1FD2DE) == $3681		; Redux room 0BE first door

org $1F85FA	; 0x0F85FA, room 0BE door pointer
	dl ice_palace_room_0BE_doors

org $1FD28B	; 0x0FD28B
ice_palace_room_0BE:
	db $E1,$0C
	db $BB,$CB,$FA,$FE,$E1,$38,$89,$34,$0D,$89,$40,$0E,$D1,$10,$0F
	db $D1,$64,$10,$88,$3B,$61,$E8,$3B,$62,$FE,$93,$5C,$FF,$33,$5C
	db $BB,$53,$FC,$89,$11,$A0,$89,$55,$A1,$D5,$11,$A2,$D5,$75,$A3
	db $9D,$92,$FF,$D4,$90,$3A,$B0,$91,$05,$98,$EB,$06
	db $FF,$FF,$FF,$FF
	db $F0,$FF
ice_palace_room_0BE_doors:
	db $81,$18,$83,$1C,$80,$00
	db $FF,$FF
.end:
assert ice_palace_room_0BE_doors_end <= $1FD2E6	; Stay inside Redux's copy of room 0BE

;----------------------------------------
; Push blocks: Redux removed two of room 09E's five blocks and added three in room 0BE.
; Put back the original five (in their original order) in the same six slots, and make
; the sixth slot belong to no room, so the game skips it.
;----------------------------------------
assert read2($04F29E) == $009E && read2($04F2A0) == $13A4
assert read2($04F2A2) == $009E && read2($04F2A4) == $179C
assert read2($04F2A6) == $009E && read2($04F2A8) == $1CA4
assert read2($04F2BA) == $00BE && read2($04F2BC) == $165A
assert read2($04F2BE) == $00BE && read2($04F2C0) == $165E
assert read2($04F2C2) == $00BE && read2($04F2C4) == $1662

org $04F2A2	; 0x0272A2
	dw $009E, $1858		; Room 09E
	dw $009E, $179C		; Room 09E
org $04F2BA	; 0x0272BA
	dw $009E, $1CA4		; Room 09E
	dw $009E, $5764		; Room 09E, the block that goes down the hole
	dw $FFFF, $FFFF		; Unused

;----------------------------------------
; Hidden items under pots
;----------------------------------------
; Room 09E: Redux added a hole under a new object. The original room has nothing hidden.
assert read3($01E2FD) == $8017DC
org $01E2FD	; 0x00E2FD
	dw $FFFF

; Room 09F: Redux took the recovery hearts out of two pots (top left, and the one left of
; center at the bottom). The original list is 6 bytes longer than Redux's, and the pot lists
; in bank $01 are packed solid, so the original list goes in the pot pointer table's slots for
; rooms $128-$13F. Those rooms don't exist: the only code that reads the table ($01E6BF) indexes
; it by the current room ($A0), which never goes above $127.
assert read2($01DCA7) == $E302		; Redux room 09F pot list pointer
assert read2($01DDB9) == $E6B0 && read2($01DDE7) == $E6B0	; Slots for rooms $128 and $13F

org $01DCA7	; 0x00DCA7, room 09F pot list pointer
	dw ice_palace_room_09F_pots

org $01DDB9	; 0x00DDB9
ice_palace_room_09F_pots:
	db $8A,$13,$0B		; Recovery heart
	db $B2,$13,$0B		; Recovery heart
	db $28,$15,$88		; Floor switch
	db $8A,$15,$08		; Small key
	db $14,$1B,$0B		; Recovery heart
	db $8A,$1B,$0B		; Recovery heart
	db $B2,$1C,$0B		; Recovery heart
	dw $FFFF
.end:
assert ice_palace_room_09F_pots_end <= $01DDE9	; Stay inside the unused slots

; Room 0BE: the original pot in the middle of the room hides the floor switch.
assert read3($01E41D) == $0B1C4C
org $01E41D	; 0x00E41D
	db $5C,$19,$88

;----------------------------------------
; Enemies
;----------------------------------------
; Room 0BE: Redux moved one enemy down one tile. Put it back.
assert read3($09E720) == $911817
org $09E720	; 0x04E720
	db $16
