# Gemling Legionnaire Tempest Flurry (Lineage Bossing)

- **Patch Version:** `0.5.5.10` (PoB2 Tree `0_5`)
- **Class / Ascendancy:** Mercenary / Gemling Legionnaire (Level 90)
- **Config Profile:** `pinnacle_boss_clean` (clean pinnacle boss, no inflated flasks/shock)
- **Verification:** PASSED (Round-trip stat drift: 0.0000%)

## Engine-Verified Pinnacle Combat Stats

| Metric | Value |
| --- | --- |
| Combined DPS | 2,586.3 |
| Full DPS | 2,586.3 |
| Hit Damage / Speed | 902.5 @ 2.87/s |
| Crit Chance / Multi | 20.0% / 315% |
| Life / Energy Shield / Mana | 2,996 / 400 / 1,103 |
| Armour / Evasion | 446 / 970 |
| Total EHP | 7,743 |
| Max Hits (Phys / Fire / Cold / Light / Chaos) | 3,606 / 12,721 / 12,721 / 9,133 / 7,004 |
| Resistances (F / C / L / Ch) | 75% / 75% / 64% / 52% |
| Attributes (STR / DEX / INT) | 107 (req 0) / 164 (req 127) / 93 (req 67) |
| Spirit (Unreserved / Total) | 119 / 149 |

## Gem Setup

- **Main Quarterstaff Skill:** `Tempest Flurry` + Breachlord's Amalgam (Lineage), Elemental Focus, Concentrated Area, Close Combat I
- **Spirit Reservation: Herald of Thunder:** `Herald of Thunder` + no supports

## Equipment & Crafting Affixes

- **Weapon 1** (RARE Aegis Quarterstaff, ilvl 82): **Tempest Quarterstaff**
  - Prefix `LocalIncreasedPhysicalDamagePercent8`: 175% increased Physical Damage
  - Suffix `LocalIncreasedAttackSpeed8`: 27% increased Attack Speed
- **Body Armour** (RARE Austere Garb, ilvl 82): **Bastion Regalia**
  - Prefix `IncreasedLife13`: +208 to maximum Life
  - Suffix `FireResist8`: +43% to Fire Resistance
  - Suffix `ColdResist8`: +43% to Cold Resistance
  - Suffix `LightningResist7`: +38% to Lightning Resistance
- **Helmet** (RARE Grinning Mask, ilvl 82): **Crown of Resolve**
  - Prefix `IncreasedLife10`: +163 to maximum Life
  - Prefix `ItemFoundRarityIncreasePrefix3`: 18% increased Rarity of Items found
  - Suffix `LightningResist7`: +38% to Lightning Resistance
  - Suffix `Intelligence9`: +35 to Intelligence
  - Suffix `Dexterity8`: +33 to Dexterity
- **Gloves** (RARE Runeforged Secured Wraps, ilvl 82): **Brawler Grips**
  - Prefix `IncreasedLife8`: +110 to maximum Life
  - Prefix `AddedLightningDamage5`: Adds 1 to 30 Lightning damage to Attacks
  - Prefix `AddedPhysicalDamage1`: Adds 2 to 3 Physical Damage to Attacks
  - Suffix `IncreasedAttackSpeed4`: 15% increased Attack Speed
  - Suffix `Dexterity9`: +35 to Dexterity
  - Suffix `FireResist8`: +43% to Fire Resistance
- **Boots** (RARE Daggerfoot Shoes, ilvl 82): **Stride Treads**
  - Prefix `MovementVelocity6`: 35% increased Movement Speed
  - Prefix `IncreasedLife8`: +110 to maximum Life
  - Suffix `ColdResist8`: +43% to Cold Resistance
  - Suffix `ChaosResist6`: +26% to Chaos Resistance
  - Suffix `AbyssModArmourJewelleryUlamanSuffixStrengthAndDexterity`: +12 to Strength and Dexterity
- **Amulet** (RARE Absent Amulet, ilvl 82): **Sovereign Talisman**
  - Prefix `IncreasedSpirit5`: +49 to Spirit
  - Prefix `MaximumLifeIncrease3`: 8% increased maximum Life
  - Prefix `IncreasedEnergyShield10`: +85 to maximum Energy Shield
  - Suffix `AllAttributes9_`: +24 to all Attributes
  - Suffix `Strength8`: +32 to Strength
  - Suffix `Dexterity8`: +33 to Dexterity
- **Ring 1** (RARE Biostatic Ring, ilvl 82): **Storm Loop**
  - Prefix `IncreasedLife8`: +110 to maximum Life
  - Prefix `LightningDamagePercent6`: 29% increased Lightning Damage
  - Prefix `AddedPhysicalDamage1`: Adds 2 to 3 Physical Damage to Attacks
  - Suffix `AllAttributes4`: +12 to all Attributes
  - Suffix `FireResist8`: +43% to Fire Resistance
  - Suffix `Dexterity8`: +33 to Dexterity
- **Ring 2** (RARE Biostatic Ring, ilvl 82): **Aegis Band**
  - Prefix `IncreasedLife8`: +110 to maximum Life
  - Prefix `ColdDamagePercent6`: 29% increased Cold Damage
  - Prefix `IncreasedMana12`: +173 to maximum Mana
  - Suffix `Intelligence8`: +32 to Intelligence
  - Suffix `LightningResist7`: +38% to Lightning Resistance
  - Suffix `ChaosResist6`: +26% to Chaos Resistance
- **Belt** (RARE Fine Belt, ilvl 82): **Girdle of Endurance**
  - Prefix `IncreasedLife10`: +163 to maximum Life
  - Prefix `IncreasedPhysicalDamageReductionRating10`: +333 to Armour
  - Prefix `IncreasedMana9`: +115 to maximum Mana
  - Suffix `Strength9`: +35 to Strength
  - Suffix `FireResist8`: +43% to Fire Resistance
  - Suffix `ColdResist8`: +43% to Cold Resistance

## Synergies & Offensive/Defensive Conflict Audit

- **Synergy:** Removing item slot 'Weapon 1: Tempest Quarterstaff' drops pinnacle DPS by 100.0% (EHP delta +0.0%).
- **Synergy:** Removing support gem 'Concentrated Area (Main Quarterstaff Skill)' drops pinnacle DPS by 25.8% (EHP delta +0.0%).
- **Synergy:** Removing item slot 'Gloves: Brawler Grips' drops pinnacle DPS by 19.9% (EHP delta -10.2%).
- **Synergy:** Defensive anchor 'Body Armour: Bastion Regalia' contributes 36.6% of pinnacle EHP (Life -247, ES -118).
- **Synergy:** Defensive anchor 'Boots: Stride Treads' contributes 26.1% of pinnacle EHP (Life -178, ES -67).
- **Conflict:** Zero-impact slot detected: 'Breachlord's Amalgam (Main Quarterstaff Skill)' (support_gem) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'Critical Overload' (passive_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Suffix pressure: elemental resistances below 75% cap (Lightning (64%)) compete with attribute/crit suffixes on rings, belt, and armour.
- **Conflict:** Physical max-hit vulnerability (3,606 under pinnacle boss hits) compared to Life+ES pool (3,396).

## Paired Endgame Atlas Skill Tree Profile (Isolated from Character Math)

- **Strategy:** Pinnacle Bossing & Breach Lineage Farming
- **Rationale:** High single-target DPS scales efficiently into Pinnacle Boss encounters and Lineage Support drop tables without relying on character-sheet map modifiers.
- **Atlas Nodes (8):** Warlord's Vendetta, Boss of the Bog, Runic Flare, Fabled Showdown, Hunt the Apex, I see your true nature now!, Pathkeepers, Abyssal Ire

## Path of Building (PoE 2) Import Code

```text
eNrlXFtz2ziyfo5-Bcun9ryMYvN-ybF3S5LlS8ZOHMm5zHlJwSIkcUyRCi-2Nb9-uwGSIiVSAuWprcysH2AK7K_R6AYajSbI03-9LHzpiUaxFwZnR8qxfCTRYBK6XjA7O_p8f_HWPvrXPzundySZf5z2U8_HO-o_O29O2Q-JxBMauAOfxPEHsqBnR5d04QOJdENnwDIgXkSPpMmcRGSS0OiGPlG_lybhbegC8ZT4Md5ew29pBAxJtDqSfKQ9O3JApAXxgnE4eaTJZRSmSxD0SEpINKPJl1x0-TvUPXn0mXO-Hw2HRyDmm9M7n6xoNE5IIsVQnB31oLtkRs_JAkrAED-l2Ix6rNuq6Vi6pVn60clOcD-N4uQwDuMlpW4BUo9t07CbaO8iOpxO6STxnugg8pLBnASTdYuq3ARsTXyb-om39D0aFQDtWDGaIFdb7BW5kf99mBD__G68FsWwzWNN0x1F11VZ240LkwLX2MJXL5n3fdDrAa0g9noWeAk9EHwXenEYvKJ_ZWizkVIf55UQ7YjGNHoiiVcVq5l3uHjwgoO0d0sCMgjjtY10fRfpHZveSQUh7wGM6SQEF1OGKKp5LDuGKtBUPYPGNm-8KRWnbNWdDNBWmsP6MRyL0rVmfJhAX0nUgrKVYjNAG2lG4LjFKMdh6gtSJlHJG1pNZOf0ZU1m6s1z-EeFUm1keB2shXO0HfzKhOYO-Z5C9Bz7O3wfeQ9pQgUI0dENr-4KSsvStWNNMUBNhmGYjcvffBV7E-LfkhdvkS5g0bknj3QtmWbKZvPUmc2TADxmE9hRtEZlXUDU0oQDS6hKsyf13cOAcxLGTUhLlnd4VS-4IoHbm0xSiLFWJQcuN_rHcxI9BjSORZcSWBqEEeOlB_HEute6s5vycxBlbawxijAmcxRrVTkYUFmWYiuqbCu7HOtaU45j7ojWJu-Q-jqYrOVzdvGt6dCuFhAyAteFgeWDT4UxzTrYEYrxxmY0yFpcia1BN5RO5pcw0kZEZL7j8lsyZnP0wLSL1GXt7mRbO1p2hycHKQqB9Yoy1GNnF6qlroYBjWar8dyj_rpLuixEn8s2IEsRKNN2GS-k9WqDrYZOGdpSLbiml5ZJcxddvVT2sbZr9W_blScSlxdFx9qjZk4vpuEn4tKt7VTjGKOw0WkHuYvC33ET6bfEQU98_wDIoe2d06mPuBAHCSzd-1WXITZaaCTvRYswjUp7ld1-n5ML2TAPVXhOYETddFIJohrX72J_3_fDyaNoRwoU03craC9JyOTxPHRnVBTCGmmFqMo3TpdL8ME4IUQZYAQGsYdXCrwtYz_xR5jNFW9o7YrUhBtYE281sDf-3GjEFEVstiTvDB03WmneGpeohVsorHkL3nIBKyjLYd2GJQ8N0fyOJFZMwegj4nppfEsT-L1ffxepf0jOiMHqUyoZx_Gj5_tSjOUdiQByJMUwyyeUXfH9Cl0saZxIF34aRau2ItyFz6DXOaYnBcLlMjXE_-u9TWMPIxr8sRLmXyEXamAYuLCTAIMJt7GJqGumn06nsfQA5Q0MvbOjKwh3fVcKp9L9PA1cGnWlL16UpGEaS30SRSwTOQkXDyThAPiVRjHNfnCm994CVsM4PicJkdxs4_qFRB4JEoVliTcqVVYZUxJN5jnb9a8L4vsP4Bwz_qcnLMeNVwPiT2LW5HWwTBMpYMnqhRdPvmOXMOeMgydiafPhxcVwcH_9ZZhJWYawcfc9SBcP2D_-H2XilGO--kG_fZ8sY-oWKXIPLtnIHVNc8KCx9CHm1GdHXzz6zG6e04R4fizEDXaZeQK7zIvxWd8T4QQx2ATsFVcZDRdLHNrUxYEiJhLL9W4JwyXBOA3NLaYpnmMvs-LL3oDECQtARbgM2D62zARrxLpyvVgSf0O1WZ2wqe9XS8qVt62UBO7FEKN4U28iruBS2r6imzx3IMKD5dmreF4lAua58io6qxPSKsvTb2iV1wmNLzohqyqaV4mAiw1MlUFRHQagXSFOQ5_2PB_X0Q3LfggDNtjBixQEIgxvwQ_xNXqD4cdkTqP8jggnmCU8qRdvzZ68XkhXLL1SURPWCPWF5Q7KUFYjNuu9rRmb1QmZpbITr7iy8h1Bj7jBYpQG3oRVi-DzaK7CgdUJmjHb51RMyOuENJFvditKyCqFJhpz2b2n0HO3vc3mzVczZNufP0Eu3OD8CWyKTawQrwufxI8bsy2ra4QnUboD_Rk23l6yeh0TnK-v44DT9nUcMJpcCKFHW2HMaGfwskYWMe5mwzMaH4wv4uGDOfCo_WA421QILx0wYnF_Vrd2FLdex2ucpME5qGT3rFh3ao9UAr5DnBdfaFt1lM__7BnNtmvjN17PCMKAK9F4s5FTsXe_osTHwwqh_zqGmw-pBEzQyAvzr-mSBG7O7WObKL9Ze2ESA1O2ezvHPG_8Kilh-V-sSnxOT_Lt4OkgDKbeTCL8hA77MaYJbuhYe0UNawAPLXmJT9kaQVI_YURsPz2h89CHTXC2SxzMcaeHG5Z4a5NYRz-ehLCFbQOYw5LZgh6frHuojUEYRekSk7ODaAUMmOspGMjNHFy6CIOLMFpstboDRFHzeTCTA2zZ1PZAWJIr393mOM02RWB57JXD9omHucHNphzTEEDd4UArpBMAbIpm7JWtdAysAAlgtlQn0hCmv79Swh4TbxpZ3ccgy5vDvByRoNy0tRcJKqn2cG9jRXxbjEHF2qcWzDG3NzOiWpm5nPcWNjM7VVmaIOo--jzT3L5DBbRVr7aS4cJdqz5XaSNplgNaj6MdTS2K04-DNILQK6nuBdeuSojHuQdrLnLpLRYhGtQV8rE1DC6hIC49hAeGXAHFR8TAx1-1RLOU3upzfDgDD4MrlvybPA7CNEjG1J-WmOwwX-zNPP_jlAWxW0tMDhukcRIubkPXm0JzbAsogbIe_PWiXrfYvmHgkxo0W7BPihWbr_PsF15eL5ZhlEj0Bf_hc4NVEYqkMb2EEQfRLXWvE7q4py9JJgKLFrAuzkIEvM4CBCmeh8-YusutDdFnLjmw5KfZwJ8uw4AheGs8oQxcsoiCdWpEwP2u3kmj3mjYyR9efEpBShqBc5xOOz068-JqFWPCPMc7yVY7cM9nTFS5w2pH9Mc7yXI60HPfm0Ac-k6SO-An_yF5wSSiBMaGlM9OiU_PjmqV7_KUq8QmIlM76Jt59zwaivAHrLDHxWCoUKjbFKcnKHZVCWqNEvokZoHeiM6gW6TTA3uDjqVLEj10MvcPXXXsDp_pEp_q7yRHEVOMLVcV84sq21ISSgseHUu4f-78omv_wEqcvxJ3fbhSFfW4plfqNZvVF-6yfPPPUeAGhbaXQhczglZjhEEUPgf4hAd6EfpPtHMZeQHr1i1s9ktmUPVNM5j2gWZQTG3LDIpdHpVcRBSLT8wpOCd3t-p_0Qy8dx0k1Pe9GeV1rKFzmOwUGf5E9tmgMMQsqNdNo4g8--CXwXDLuDNKAzoNoxkoEbxTCt5d-hrBNmptSV3ZNKSidljqU8LcJ_w0zUMNq8hbhu25biwpWK3JJcu5zBlhNfdAMSdUGeGmzyqTKUaj-8qGwNrcTXP7rzQMNihMsYFi1AyUcRJ5LpXuQXVu3DknsxmNpmGYwDgIaWmAKOaWxzXUw0aEVjFWfjIhN1fdcGl0u6rJ63H7V7mhsDEDnaPBLJlLJHD_RhPerLMjPmal3iyQ7sEG8YIEnd5DjHrtQWxHEzFTGZuTV3eYHtmzmE7FG1cNZBtlo1UGClhJx5vE96X10yiYlxUT_bXd8mHz0aqdj2EESg3DZafvhXhKA1zwCJyjoAFVAe-rOmVDrt1vFgsK-txsjm2atSly-u8zr11jXh7O98Ef_afMy3xmZtlfFKsSZOGTnnwibsRIu4KqJq_79zepU2PSSy9yfYphafH0qHPhBVTqUz_psEdh0tgPucGErGyqArExTChWyZOsOBKMGtMaVR_bclvztzZoc3J_zy7-zSmaU_KAxzXH4-Xdw-fRDZ5K46kQjpSKrEcFIu-ESONnsmyPUw-ANDel1eKuqL-gSS1ArQX0Q3cllQ8wbKD0WtSlD9FMXAswGpoJk3p6s5aex0S1AKsWgC66wZh2M6CNSRhAqwU49X0G99KCP3dESmuE2hqhtUCw0wOtpOKINlL1Wva717LXN3TWij_Sr_mzjyNcu0BRR_uePlNfMnR8i1QKQpeyOaAXL5UKMjAVW9PXDPjPjAEmB5jUEVzwbzl8CAM8lQGVH0rTXkJK6X-UFsDS9P9T0GoLNHciBzULzqSK40sHTy6_Ob2PiAsLBB4-_koxQor5w2WWlsKrDyGEwkiKtfmPU5Z8xn31c899wvX1Pgz9uMhGk-WSBuvn5C6NEy8g2REwnz_7P2VHSPOcdHasOMnOS7PF65IubvjnN6qf7igTZFEHe97GktkwIslkBXfW0rAcd7rEpDnU44FWuNe7ucEz96wq7q_O78Z53rtSeYHbvurHCfhD_EzecgacV24-AIDw1U9hrAbZ0f-83icP2DV8dbaSE5cYF_65kd5aN0wxG3XsBEB2mByPmmfyUzxhzq7504ZT6I004c_MM4XKR3lF6TjDBJ-QMHa8CzDqHohf8C1XqtXKorMz7ixuaUJckhA-jE5QmydMYtQ_fzSQv9aQfWAFzYezHF952n734UfFysgIW6lw4u8D8JcnwC7XgUtfzo4Cz69WZSpj9U_8OP4Wq2x-_RR6O1kP3D7sgiZzP4zcuLcg_owsCu0pZeWt6f4XIqP4_2KpIK_XY9ZEHf_DtLnNKWviZ9JsXFLt0Gd5O-JfhJM0rldrQSNlRDuVWeX4usFZ5fWTq3IQBvislj2I5Me-6tVZpoOFkZI9Ci3TI_nrVLrJ7WdXqh_GdMDeQ2rQJhJInEK63qfKNbdXanHNqKrAU-7tD18VeZZWKn1D6J209bLW33eN5F39OC06WrtK1iik3u4b7F5n9E3ZDrc445wZvI0tuaT11ixeo7yPKH2nKKau_JQW7rFP1kHkvMpfOCzeN6y19fZriYWpy5beYJZbumS-dcPZR_I22_9p7JlH77CZKeWgCgNnGa4sh3_0M4VsmY259jM5yyF-g42ru4Ak8h5pg5nZ5xfK5DWGbm59y8LZZX7giG_M8BInUb5BYyJmR4rxR_mri1mWjRRjCzPwUUAyYbOvKWrZRxazPBC_LhE6OEDwiMwqe1uMbf1hnw8XpiZ3LVXt4lvPXcOQla5tmE5XkVXd6sI0l_Uum-xYWkCm6Qrc1TVdZhC81nWzqximYkNpWUZXMRUTri3ZxtLQobRtW-2qimrpWNoylBagoDQMLC2nq2qKoUHpOFCvm9C6amhIb1o21FiOAihbNrDULCwNrHEMBSgdx3C6miwDSlNMR4XSMg0oHaDXVAu6pekog2baKpaOBjW2aZldzVEdu6vLliljaWtdXdUApQOR0tUNFeTXDUtWoXRAM7qpOFZXt0BoKB3goNuyjKWpGV1sBFCOaVhdQ3ZAcpAPtGdoimx3WVIGtKxbcG0YGtwFBRtQqiaWDtZbKugcP3IkY2lDvYU8DVuRHSg1FUsDZDMcQwN6B7VnypqpQmnIRtdUFNChCUayuyyL0wXJVKjRZQNKQ5YddAWYu4bB06uONuYzNnPdCQzX0rc4szMCp59HN9w7zJNkGb87OXl-fj5ekmQeTumL59PjSbg4WQJjGOZv2Rx7i5xOevDXnz2ef35-r_aS64tw_sW5_vYY9lfK55tvj8nifBR97H3Sv8FSePfp2gn-sMNPcX_4-zAYfH5Z3l9f3K--3CVfhsry5dvDy2yk3lLy6_ukv1DHD8n7p2_Bhw_uJ1f5pj3dTvtf7D-Ct443_PVOWfbP_Zfx_8-Wth7Ib_2HHz-i-HawmkcfR8nVVx3AYaoT561lKs_T4NeriSPL6vffkiRKVDugj4kj61-teUqvXP1J-12l91Pz_c1y9vbpV-sieDr_-P2t_Vukv38K9e_TIfTy7Ix7hFxTWSYuzjwFvhCBRyvizMkWz0jzGxKECx_4RMWFISmu4yTKr3OvU2EGzgZcCfM66Gtyn4PvkmevxIMfZIyazyn-EYZ5nkjjv74xb4lXv2VH509Ptj4e-28LDHde
```
