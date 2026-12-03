# Gemling Legionnaire Storm Wave (Lineage Bossing)

- **Patch Version:** `0.5.5.10` (PoB2 Tree `0_5`)
- **Class / Ascendancy:** Mercenary / Gemling Legionnaire (Level 90)
- **Config Profile:** `pinnacle_boss_clean` (clean pinnacle boss, no inflated flasks/shock)
- **Verification:** PASSED (Round-trip stat drift: 0.0000%)

## Engine-Verified Pinnacle Combat Stats

| Metric | Value |
| --- | --- |
| Combined DPS | 3,910.5 |
| Full DPS | 3,910.5 |
| Hit Damage / Speed | 2,511.1 @ 1.56/s |
| Crit Chance / Multi | 20.0% / 315% |
| Life / Energy Shield / Mana | 3,057 / 403 / 1,124 |
| Armour / Evasion | 458 / 970 |
| Total EHP | 8,004 |
| Max Hits (Phys / Fire / Cold / Light / Chaos) | 3,671 / 12,950 / 12,950 / 10,072 / 7,134 |
| Resistances (F / C / L / Ch) | 75% / 75% / 67% / 52% |
| Attributes (STR / DEX / INT) | 111 (req 0) / 167 (req 127) / 96 (req 67) |
| Spirit (Unreserved / Total) | 119 / 149 |

## Gem Setup

- **Main Quarterstaff Skill:** `Storm Wave` + Breachlord's Amalgam (Lineage), Elemental Focus, Concentrated Area, Close Combat I
- **Spirit Reservation: Herald of Thunder:** `Herald of Thunder` + no supports

## Equipment & Crafting Affixes

- **Weapon 1** (RARE Aegis Quarterstaff, ilvl 82): **Tempest Quarterstaff**
  - Prefix `LocalIncreasedPhysicalDamagePercent8`: 177% increased Physical Damage
  - Suffix `LocalIncreasedAttackSpeed8`: 28% increased Attack Speed
- **Body Armour** (RARE Austere Garb, ilvl 82): **Bastion Regalia**
  - Prefix `IncreasedLife13`: +211 to maximum Life
  - Suffix `FireResist8`: +44% to Fire Resistance
  - Suffix `ColdResist8`: +44% to Cold Resistance
  - Suffix `LightningResist7`: +39% to Lightning Resistance
- **Helmet** (RARE Grinning Mask, ilvl 82): **Crown of Resolve**
  - Prefix `IncreasedLife10`: +169 to maximum Life
  - Prefix `ItemFoundRarityIncreasePrefix3`: 18% increased Rarity of Items found
  - Suffix `LightningResist7`: +39% to Lightning Resistance
  - Suffix `Intelligence9`: +36 to Intelligence
  - Suffix `Dexterity8`: +33 to Dexterity
- **Gloves** (RARE Runeforged Secured Wraps, ilvl 82): **Brawler Grips**
  - Prefix `IncreasedLife8`: +115 to maximum Life
  - Prefix `AddedLightningDamage5`: Adds 1 to 31 Lightning damage to Attacks
  - Prefix `AddedPhysicalDamage1`: Adds 2 to 3 Physical Damage to Attacks
  - Suffix `IncreasedAttackSpeed4`: 16% increased Attack Speed
  - Suffix `Dexterity9`: +36 to Dexterity
  - Suffix `FireResist8`: +44% to Fire Resistance
- **Boots** (RARE Daggerfoot Shoes, ilvl 82): **Stride Treads**
  - Prefix `MovementVelocity6`: 35% increased Movement Speed
  - Prefix `IncreasedLife8`: +115 to maximum Life
  - Suffix `ColdResist8`: +44% to Cold Resistance
  - Suffix `ChaosResist6`: +26% to Chaos Resistance
  - Suffix `AbyssModArmourJewelleryUlamanSuffixStrengthAndDexterity`: +14 to Strength and Dexterity
- **Amulet** (RARE Absent Amulet, ilvl 82): **Sovereign Talisman**
  - Prefix `IncreasedSpirit5`: +49 to Spirit
  - Prefix `MaximumLifeIncrease3`: 8% increased maximum Life
  - Prefix `IncreasedEnergyShield10`: +87 to maximum Energy Shield
  - Suffix `AllAttributes9_`: +24 to all Attributes
  - Suffix `Strength8`: +33 to Strength
  - Suffix `Dexterity8`: +33 to Dexterity
- **Ring 1** (RARE Biostatic Ring, ilvl 82): **Storm Loop**
  - Prefix `IncreasedLife8`: +115 to maximum Life
  - Prefix `LightningDamagePercent6`: 29% increased Lightning Damage
  - Prefix `AddedPhysicalDamage1`: Adds 2 to 3 Physical Damage to Attacks
  - Suffix `AllAttributes4`: +13 to all Attributes
  - Suffix `FireResist8`: +44% to Fire Resistance
  - Suffix `Dexterity8`: +33 to Dexterity
- **Ring 2** (RARE Biostatic Ring, ilvl 82): **Aegis Band**
  - Prefix `IncreasedLife8`: +115 to maximum Life
  - Prefix `ColdDamagePercent6`: 29% increased Cold Damage
  - Prefix `IncreasedMana12`: +176 to maximum Mana
  - Suffix `Intelligence8`: +33 to Intelligence
  - Suffix `LightningResist7`: +39% to Lightning Resistance
  - Suffix `ChaosResist6`: +26% to Chaos Resistance
- **Belt** (RARE Fine Belt, ilvl 82): **Girdle of Endurance**
  - Prefix `IncreasedLife10`: +169 to maximum Life
  - Prefix `IncreasedPhysicalDamageReductionRating10`: +342 to Armour
  - Prefix `IncreasedMana9`: +120 to maximum Mana
  - Suffix `Strength9`: +36 to Strength
  - Suffix `FireResist8`: +44% to Fire Resistance
  - Suffix `ColdResist8`: +44% to Cold Resistance

## Synergies & Offensive/Defensive Conflict Audit

- **Synergy:** Removing item slot 'Weapon 1: Tempest Quarterstaff' drops pinnacle DPS by 100.0% (EHP delta +0.0%).
- **Synergy:** Removing support gem 'Concentrated Area (Main Quarterstaff Skill)' drops pinnacle DPS by 24.4% (EHP delta +0.0%).
- **Synergy:** Removing item slot 'Gloves: Brawler Grips' drops pinnacle DPS by 20.0% (EHP delta -10.3%).
- **Synergy:** Defensive anchor 'Body Armour: Bastion Regalia' contributes 36.6% of pinnacle EHP (Life -251, ES -118).
- **Synergy:** Defensive anchor 'Boots: Stride Treads' contributes 26.0% of pinnacle EHP (Life -194, ES -68).
- **Conflict:** Zero-impact slot detected: 'Breachlord's Amalgam (Main Quarterstaff Skill)' (support_gem) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'Critical Overload' (passive_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Suffix pressure: elemental resistances below 75% cap (Lightning (67%)) compete with attribute/crit suffixes on rings, belt, and armour.
- **Conflict:** Physical max-hit vulnerability (3,671 under pinnacle boss hits) compared to Life+ES pool (3,460).

## Paired Endgame Atlas Skill Tree Profile (Isolated from Character Math)

- **Strategy:** Pinnacle Bossing & Breach Lineage Farming
- **Rationale:** High single-target DPS scales efficiently into Pinnacle Boss encounters and Lineage Support drop tables without relying on character-sheet map modifiers.
- **Atlas Nodes (8):** Warlord's Vendetta, Boss of the Bog, Runic Flare, Fabled Showdown, Hunt the Apex, I see your true nature now!, Pathkeepers, Abyssal Ire

## Path of Building (PoE 2) Import Code

```text
eNrlXFtz27iSfo5-BctbZ1-i2LxfsvY5JcnXjB07kpxk9iUFi5DEMUUqvNjW_PrTDZAUKZEyKE9t5cz6AabA_hqNbqDRaII8_tfLwpeeaBR7YXByoBzKBxINJqHrBbOTg_vx-Qf74F__7BzfkWR-O-2nno931H923h2zHxKJJzRwBz6J489kQU8OLujCBxLpms6AZUC8iB5IkzmJyCSh0TV9on4vTcKb0AXiKfFjvL2G39AIGJJodSD5SHty4IBIC-IFo3DySJOLKEyXIOiBlJBoRpOvuejyD6h78ugz5zwenp0dgJjvju98sqLRKCGJFENxctCD7pIZPSULKAFD_BQAqqFA701F1VRNU42Do53gfhrFyX4cRktK3QKkHBqGpTXR3kX0bDqlk8R7ooPISwZzEkxKLcpNwNbEN6mfeEvfo1EB0A6Vxk5cbrFX5Eb-4zAh_undaM3ZUeRD3TJMw1IURd-NC5MC19jCNy-Z933Q6x6tIPZqFngJ3RN8F3pxGLyhf2Vos5FSH-eVEO2QxjR6IolXFauZd7h48IK9tNeLKLmd8kE6JK6Xxjc0iWhc8HEOrSbsDQnIIIzX9jX1XaR3zDUkFYT8CmBEJyG4pzLEcQ5N01IFWqrHNzZ57U2pOGWr3mSAttLs14-zkShda8b7CfSNRC0oWyk2A7SRZgg-X4xyFKa-IGWydrsw25rITunLmsy0mqf_zwql2kh5FZTmhbmDX5mwueFT-hSi03m9w-PIe0gTKkCIPvLs8q6gtGVZP9RVQ9dsp3HZnK9ib0L8G_LiLdIFLFZj8kjXYmmmpTTPm9k8CcDTNoFhoWv2HucQ7jQCVcfY4YJ9dz_gnIRxE9JStB0u1QsuSeD2JpMUgrNVKY7R7EYLk-gxoHEsugbBmiKMGC09CETWvdad3ZT3QZS1UZo7wpjMTaxV5RzasNZZiq2osq3scqvrcSQb1o4wb_IRqa-CyVo-Zxffmg7tagEhQ3BcGJE--FQY06yDHTEcb2xGg6zFldgKdE3pZH4BI21IRGY7Lr4lY6r6Tu0idVm7O9nWjhZVF4O0UBQC6xVl7GyspabOAhrNVqO5R_11h3RZE6HPJRuQpQiU6bqMF9J5tcFWA6cMbakWXM9LS6S5i65eKvtQ27Xyt-3KE4nLC6JjybvVzOnFNPxEXLq1C2scYxT2R-0gd1H4B-49_ZY46Inv7wHZt71TOvURF-IggZX7ddVliI0W5OZNziJM1xGabtg7jcjJhWyYRyo8lTCkbjqpBFCNLqNIC_T9cPIo2pECxfTdCtpLEjJ5PA3dGRWFsEZaIaryjdLlEjwwTghRBhh_QeThlYJuy3id-BZmc9kbGsquOE24gTXxZgPWq-HnRiOmKGKzpd2B40YrhipALdxCYc0b8JYLWD9Z6usmLGe_tEZNV0Df5uAV7mPo5ejR8_1124easyt7FlMYNrV5icaZdZ76-ySrGKw-l5NxZJJLMZZ3JALIgRSDn5hQdpXtA8NoIX0jT7Rt83fhM1hljjlRgVC7TA17h3Vjjb2LaPDnSph_hVyogbPAhV0IGEu4jU1EXTP9dDqNpQcor2HgnhxcQqjsu1I4lcbzNHBp1JW-elGShmks9UkUsfTnJFw8kIQD4FcaxTT7wZmOvQWspXF8ShIiudmW9yuJPBIkCktNb1SqrDKmJJrMc7brX-fE9x_AtWb8j49YYh2vBsSfxKzJq2CZJlLAMuQLL578wC5hohsHTsRy9Wfn52eD8dXXs0zKMoSNuR9BunjA_vH_KBOnHPG1E_rt-2QZU7fIy3twyUbtiOJyCY2lDzGnPjn46tFndvOUJsTzYyFusEPNs-ZlXozP-p4IJ4jgJmCvuMrobLHEoU1dHChiIrEE85YwXBKM8tDcYpriif0yK75oDkicsPBVhMuA7YHLTLBGrCtXiyXxN1Sb1QmberxaUq68baUkcC-GCMebehNxBZeeFVR0k-cdRHiw5H4Vz6tEwDxBX0VndUJaZQ8HNrTK64TGF52QVRXNq0TAxfanyqCoDgPQrhCnM5_2PB8X1A3Lfg4DNtjBixQEIgxvwA_xFX6D4W0yp1F-R4QTzBKeDoy3Zk9eL6QrlpqpqAlrhPrC8g5lKKsRm_Xe1ozN6oTMUtnHV1xZ-Y6gR9xgMUwDb8KqRfB5LFjhwOoEzZjtkiom5HVCmsi3yhUlZJVCE4257N5T6Lnb3mbz5psZss3TXyAXbo_-AjbFFliI17lP4seN2ZbVNcKTKN2Bvodtu5es3sYE5-vbOOC0fRsHjCYXQujhVhgz3Bm8rJFFjLvZ8IzGe-OLeHhvDjxq3xvONhXCSweMWNyb1a0dxa238RolaXAKKtk9K9adekUqAd8hzosvtK06yud_9nxn27XxG29nBGHApWi82cip2PlfUuLjCYnQfxvDzQdcAiZo5IXZ23RJAjfndtsmym_WXpjEwJTt3k4xSxy_SUpY_herEp_jo3w7eDwIg6k3kwg_FsR-jGiCGzrWXlHDGsCTUl7iU7ZGkNRPGBHbT0_oPPRhE5ztEgdz3OnhhiXe2iTW0Y8mIWxh2wDmsGS2oMdn8h5qYxBGUbrE1O4gWgED5noKBnIzB5cuwuA8jBZbre4AUdR8HszkAFs2tVcgLEWW725znGabIrA89sphr4mHmcXNphzTEEDd4UArpBMAbIpmvCpb6exZARLAbKlOpCFMnn-jhD1i3jSy-hqDLOsO83JIgnLT1qtIUEm1h682VsS3xRhUrNfUghnq9mZGVCszl7PmwmZmRzlLE0R9jT7PU7fvUAFt1autVLpw16pPZdpImuWA1uNoR1OL4sjlII0g9Eqqe8G1qxLicerBmotceotFiAZ1hXxsDYMLKIhL9-GBIVdA8QEz8PFXLdEspbe6j_dn4GFwxZJ_k8dBmAbJiPrTEpMd5ou9meffTlkQu7XE5LBBGifh4iZ0vSk0x7aAEijrwV8v6nWL7TsGPqpBswX7qFix-TrPfuHl1WIZRolEX_AfPjNYFaFIGtMLGHEQ3VL3KqGLMX1JMhFYtIB1cRYi4HUWIEjxPHzG1F1ubYg-c8mBJT8HB_50GQYMwVvjCWXgkkUUrFNDAu539VEa9oZnnTFdLGmcSF9SkJJG4Byn006Pzry4WsWYMM_xUbLVDtzzGRNV7rDaIf35UbKcDvTc9yYQh36U5I5iWf-QvGASUQJjQ8pnp8SnZ0e1y3d5ylViE5GpHfTNvHseDUX4A58cFYOhQqFuUxwfodhVJag1SuiTmAV6QzqDbpFOD-wNOpYuSPTQydw_dNWxO3ymS3yqf5QcRUwxtlxVzHtVUaQklBY8OpZw_9x5r-v_wEqcvxJ3fbhSFfW4plfqNYfVF-6yfPOvUeAGhfYqhS5mBK3GCIMofA7wCQ_0IvSfaOci8gLWrRvY7JfMoOqbZjDtPc2gmM6WGZTKqOQiolh8Yk7BObm7Vf9eM_HeVZBQ3_dmlNdpWHcKk50iw1_IPhsUhpgF9bppFJFnH_wyGG4Zd4ZpQKdhNAMlgndKwbtL3yLYRq0tqSubhlTUDkt9Spj7hJ-mua9hFWPLsD3XjSU27TSlZDmXOSOs5h4o5oQqI9z0WWUyxWx0X9kQWJu7aW7_Jw2DDQpTbKAYNQNllESeS6UxqM6NO6dkNqPRNAwTGAchLQ0QxdzyuIa634jQjLKx8iMKubnqhkuj21VNXo_bv8oNRcd66BwNZslcIoH7N5rwZp0d8TEr9WaBNAYbxAsSdHoPMeq1B7EdTcRMZWxOXp05Zf4splPxxlUD2VbZaJWBAlZixiC-L62fRuVuODfRf7Zb3m8-WrXzEU-vXIfhstP3QjylAS54CM5R0ICqgPdVnbIh1-43iwUFfe57Rasza1Pk9P_PvHaNeXk43wd_9H9lXuYzM8u-VyyzTI5PenLLbMRIu4KqJq_79zepU2PSCy9yfYphafH0qHPuBVTqUz_psEdh0sgPucGErGyqArHxe01nc5QnWYFGlWtMa1Z9bMttzd_aoM3J_Vd28e-O0ZySBzyuOB4v7x7uh9d4Ko2nQjhSKrIeFYi8EyKNnsmyPU7dA9LclFaLu6T-gia1ALUW0A_dlVQ-wLCB0mtRFz5EM3EtwGhoJkzq6c1aeh4T1QKsWgC66AZj2s2ANiZhAK0W4NT3GdxLC_7cESmtEWprhNYCwU4PtJKKI9pI1WvZ717LXl_TWSv-SL_mz77IcOUCRR3tJ_pMfcnQ8f1TKQhdyuaAXryOKsjAVGxNXzPgPzMGmBxgUkdwwT8g8TkM8FQGVH4uTXsJKaX_UloAS9P_L0GrLdDciezVLDiTKo4vHTy5_O54HBEXFgg8fPyNYoQU84fLLC2FV59DCIWRFGvzH8cs-Yz76uee-4Tr6zgM_bjIRpPlkgbr5-QujRMvINkRMJ8_-z9mR0jznHR2rDjJzkuzxeuCLq75Nz-q3wspE2RRB3vexpLZMCLJZAV31tKwHHe6xKQ51OOBVrjXu77G8_asKu6vTu9Ged67UnmO277qFxH4Q_xM3nIGnFduPgCA8NVPYawG2bH_vN4nD9g1fO22khOXsjca8BsnvbVumGI26tgJgOwwOR41z-SneMKcXfOnDcfQG2nCn5lnCpUP8orScYYJPiFh7HgXYNQ9EL_gW65Uq5VFZ2fcWdzQhLgkIXwYHUH7R0xguGCbQv5GQ_ZBF7QcTnB8V6r6ysPPinGRATIvOPBXAPi7EmCKq8ClLycHgedXqzItsfonfgK_wiabTr-Imopx2odNz2Tuh5Eb9xbEn5FFoTGlrLA13X9DIBT_TywV5A36403U8d9Pk9ucsiZ-Jc3GJdWe-SxNR_zzcJLG9WotaKSMaKcyqxzfNjCrvH5xVQ7CAB_NsueO_JRXvTrLdBJ-JOYVhZbpkfxtKt3k9qsr1Q9jOmCvHTVoEwkkTiFdvabKNbc3anHNqKrAY-7d918EeVJWKn2n6KO09W7W321JjIs1kXf1dlp0tHZlrFFIvd032L3N6Juy7W9xxjkzeBtbcknrrVm8MTmOKP2oKKau_JIW7rHP4kGgvMrfLyxeL6y19fZbiIWpy5beYJZbumS-dcPZh_g22_9l7JkH67B3KaWcCgNnCa0sZf8rRrZc-5mc5Yi-wcbVoD-JvEfaYGb2rYYyeY2hm1vfsnB2mZ8v4vswvMRJlO_HmIjZCWL8Uf6yY5ZUI8XYwoR7FJBM2OyLjVr2Iccs7cOvS4QODhA8EbPKXg5jO33Y1sOFqcldS1W7iq6rXcOQla5tmE5XkVXd6sI0l_Uum-xYWkCm6Qrc1TVdZhC81nWzqximYkNpWUZXMRUTri3ZxtLQobRtW-2qimrpWNoylBagoDQMLC2nq2qKoUHpOFCvm9C6amhIb1o21FiOAihbNrDULCwNrHEMBSgdx3C6miwDSlNMR4XSMg0oHaDXVAu6pekog2baKpaOBjW2aZldzVEdu6vLliljaWtdXdUApQOR0tUNFeTXDUtWoXRAM7qpOFZXt0BoKB3goNuyjKWpGV1sBFCOaVhdQ3ZAcpAPtGdoimx3WQ4GtKxbcG0YGtwFBRtQqiaWDtZbKugcv4ckY2lDvYU8DVuRHSg1FUsDZDMcQwN6B7VnypqpQmnIRtdUFNChCUayuyxp0wXJVKjRZQNKQ5YddAWYqobB06uONuYzNlPbCQzX0vc-syMBx_fDa-4d5kmyjD8eHT0_Px8uSTIPp_TF8-nhJFwcLYExDPMPbI59QE5HPfjrzx5P758_qb3k6jycf3Wuvj-G_ZVyf_39MVmcDqPb3hf9OyyFd1-unOBPO_wS98_-OAsG9y_L8dX5ePX1Lvl6pixfvj-8zIbqDSW_fUr6C3X0kHx6-h58_ux-cZXv2tPNtP_V_jP44Hhnv90py_6p_zL639nS1gP5g__w82cU3wxW8-h2mFx-0wEcpjpxPlim8jwNfrucOLKs_vg9SaJEtQP6mDiy_s2ap_TS1Z-0P1Q6npqfrpezD0-_WefB0-ntjw_275H-6SnUf0zPoJcnJ9wj5JrKEm9x5inw_Qc8SRFnTrZ4JJrfkCBc-MwnKi4MSXEdJ1F-nXudCjNwNuBKmNdBX5P7HHx1PHsDHvwgY9R8LPHPMMzTQhr_9Z15S7z6PTspf3y09YHafwO-wZch
```
