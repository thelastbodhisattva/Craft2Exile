# Tactician Tempest Flurry (Defensive Ehp)

- **Patch Version:** `0.5.5.10` (PoB2 Tree `0_5`)
- **Class / Ascendancy:** Mercenary / Tactician (Level 90)
- **Config Profile:** `pinnacle_boss_clean` (clean pinnacle boss, no inflated flasks/shock)
- **Verification:** PASSED (Round-trip stat drift: 0.0000%)

## Engine-Verified Pinnacle Combat Stats

| Metric | Value |
| --- | --- |
| Combined DPS | 1,173.9 |
| Full DPS | 1,173.9 |
| Hit Damage / Speed | 377.8 @ 3.11/s |
| Crit Chance / Multi | 10.0% / 200% |
| Life / Energy Shield / Mana | 2,723 / 520 / 1,027 |
| Armour / Evasion | 2,728 / 20 |
| Total EHP | 7,526 |
| Max Hits (Phys / Fire / Cold / Light / Chaos) | 3,911 / 13,057 / 13,057 / 10,156 / 4,589 |
| Resistances (F / C / L / Ch) | 75% / 75% / 67% / 26% |
| Attributes (STR / DEX / INT) | 160 (req 67) / 170 (req 157) / 146 (req 86) |
| Spirit (Unreserved / Total) | 146 / 161 |

## Gem Setup

- **Main Quarterstaff Skill:** `Tempest Flurry` + Elemental Focus, Concentrated Area, Close Combat I
- **Spirit Reservation: Herald of Thunder:** `Herald of Thunder` + no supports

## Equipment & Crafting Affixes

- **Weapon 1** (RARE Aegis Quarterstaff, ilvl 82): **Tempest Quarterstaff**
  - Prefix `LocalIncreasedPhysicalDamagePercent8`: 177% increased Physical Damage
  - Suffix `LocalIncreasedAttackSpeed8`: 28% increased Attack Speed
- **Body Armour** (RARE Runeforged Seastorm Mantle, ilvl 82): **Bastion Regalia**
  - Prefix `IncreasedLife13`: +211 to maximum Life
  - Suffix `FireResist8`: +44% to Fire Resistance
  - Suffix `ColdResist8`: +44% to Cold Resistance
  - Suffix `LightningResist7`: +39% to Lightning Resistance
- **Helmet** (RARE Cryptic Crown, ilvl 82): **Crown of Resolve**
  - Prefix `IncreasedLife10`: +169 to maximum Life
  - Prefix `ItemFoundRarityIncreasePrefix3`: 18% increased Rarity of Items found
  - Suffix `LightningResist7`: +39% to Lightning Resistance
  - Suffix `Intelligence9`: +36 to Intelligence
  - Suffix `AbyssModArmourJewelleryKurgalSuffixDexterityAndIntelligence`: +14 to Dexterity and Intelligence
- **Gloves** (RARE Adherent Cuffs, ilvl 82): **Brawler Grips**
  - Prefix `IncreasedLife8`: +115 to maximum Life
  - Prefix `AddedLightningDamage5`: Adds 1 to 31 Lightning damage to Attacks
  - Prefix `AddedPhysicalDamage1`: Adds 2 to 3 Physical Damage to Attacks
  - Suffix `IncreasedAttackSpeed4`: 16% increased Attack Speed
  - Suffix `Dexterity9`: +36 to Dexterity
  - Suffix `FireResist8`: +44% to Fire Resistance
- **Boots** (RARE Cryptic Leggings, ilvl 82): **Stride Treads**
  - Prefix `MovementVelocity6`: 35% increased Movement Speed
  - Prefix `IncreasedLife8`: +115 to maximum Life
  - Suffix `ColdResist8`: +44% to Cold Resistance
  - Suffix `Strength8`: +33 to Strength
  - Suffix `AbyssModArmourJewelleryKurgalSuffixDexterityAndIntelligence`: +14 to Dexterity and Intelligence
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
  - Suffix `ColdResist8`: +44% to Cold Resistance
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
- **Synergy:** Removing support gem 'Concentrated Area (Main Quarterstaff Skill)' drops pinnacle DPS by 23.8% (EHP delta +0.0%).
- **Synergy:** Removing item slot 'Gloves: Brawler Grips' drops pinnacle DPS by 20.4% (EHP delta -5.8%).
- **Synergy:** Defensive anchor 'Body Armour: Bastion Regalia' contributes 34.7% of pinnacle EHP (Life -235, ES -85).
- **Synergy:** Defensive anchor 'Helmet: Crown of Resolve' contributes 23.8% of pinnacle EHP (Life -188, ES -102).
- **Conflict:** Zero-impact slot detected: 'Ascendancy Node 12054' (ascendancy_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'A Solid Plan' (ascendancy_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'Ascendancy Node 29162' (ascendancy_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'Cannons, Ready!' (ascendancy_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'Life from Death' (passive_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Suffix pressure: elemental resistances below 75% cap (Lightning (67%)) compete with attribute/crit suffixes on rings, belt, and armour.
- **Conflict:** Chaos mitigation gap: Chaos Resistance is 26% (Chaos max hit 4,589).
- **Conflict:** Tight attribute requirements (DEX (+13 margin)): gear swaps can disable gems or equipment.
- **Conflict:** Physical max-hit vulnerability (3,911 under pinnacle boss hits) compared to Life+ES pool (3,243).

## Paired Endgame Atlas Skill Tree Profile (Isolated from Character Math)

- **Strategy:** Expedition & Waystone Sustain
- **Rationale:** Balanced clear and survivability maximize high-tier Waystone sustain and crafting currency.
- **Atlas Nodes (7):** Valuable Paths, Pathkeepers, Competing Explorers, Archaeological Interest, Enigmatic Intensification, Atop the World, Close to the Surface

## Path of Building (PoE 2) Import Code

```text
eNrtPFtz2zrOz82v0GRnn-omul8y6e7YjnM5mzSpnban56XDSHSsDS05uiRxf_0CpCRLtuRIzpmdfme_PDASCYAkQIAASOv4ny9zJj3RKPbD4OO-ciDvSzRwQ88P7j_uf7k9_WDv__Mfe8c3JJldTwepz7BF_cfeu2P-IpHYpYE3ZCSOP5E5_bh_S9zEd30S7EvujETwRqNL-kRZP03Cq9ADkClhMYXmFdIVjYAMiZb7EkPYj_sODGRO_GASug80OYvCdAHD25cSEt3T5Gs-YPkH1D359FlQvh2PRvswuHfHN4wsaTRJSCLFUHzc78MkyT09IXMoAYewFBA0yzqwTNmxTcWxTHv_cCvyII3iZDcKkwWl3grpQJEtXW8CvonoaDqlwMgnOoz8ZDgjgbvqUpGbEDsDX6Us8RfMp1GBoDbBn9fQbiR-GyaEndxMVrCKpR3YpmM4tmPIyna8MCnwGnv45iezAQOu7tAL4l7cB35Cd0S-Cf04DN4wvzJqs4RSxkDdWsGOaUyjJ5L41WE10w7nd36wE_euSECGYbySUfNKRtAbrtxJBUN-BWFC3RDMShlF0cwDS7U0s0Vf9RQaO730p7Q9ZKf5ZAhdR7PbPEaTtnCdCe82oG8k6gDZibEZQpfRjMFut4OchClrCZmsLKdibtHOxzKkaTUBntCXFT1rG70KpNFI8CIoqZBubiFYhrTN5gE-hWhkXmfNbeTfpQltAYg2cXR-U0BahmoeyKasm4Zi6I1Tu5ktY98l7Iq8-PN0DvvTLXmgq5FpjqI0K9n9LAnAuDYhK7JiNDLh1I9oI6ImN0tjGDJvN8QZCeMmTN2wnWar6AfnJPD6rpuCN7Zcdec4RqOQSfQQ0Dhuu-3ANtIaY7LwwfEoKY2yHfJLEGV9tFnH6ziZTSlQHfnAtDVVdWzYT0xjmw1eeUSWqm3x69wjhL4I3NKcttGtmdC2HhBlDFYOXdA7RlvjNPNgi9smOrunQdZjabmAm7sN65JSd3YGi21M2ug8btalAanWVgYjdJnBW8nWLZgtHVRROvAKEet5pVsH6jasjrwaBTS6X05mPmWrKRlqK_h8bEOyaIPKuV3GL3O92fWq9ljHklaD7cgXdAFWPFe0bXD1o1Ll5kWN3kLXuTyRuLw1vsZnAV5hsbGFtkfX4q_mpUkhMOqEcROF_8aAk3VDg3kw1h1jx95O6JQhWogLBPbu1YrWjQPzFay1ThoZ3Y_mYRqVzay9VYoCvmL-DeU1l0UkEcbUS92KM6U22o0iITBgofvQlmMFFmd7J9R-khD34ST07rvJthNGdXyTdLEAQ4xK0ZYAemLgg_glX90yXge-BoWumERlm8fWuoMVcPsOCk90rRfTaomx3pW81Ydc60U1W0C37qEQ5xVYzDnsozztdRWWduIDzdK25L1iCmIfE89P4yuawPvKwDdKNWW7ZJo4Wn0iJqM4efAZk2Isb0gEKPtSDKruUv4kQhc6X9A4kU5ZGpWdpXZDuAmfgbEzTGm2cJzL0BAJrPaMxhlGNPi5bE2_At6qg1HgQUwBAmvdxzpGXTeDdDqNpTsoL2Htfdw_B8eXeVI4lW5naeBhqtIN53ckEc3wlkYxzV4EiVt_DjtgHJ-QhEheFrF-JZFPgkTheeS1SpVXxpRE7iwnu3o7JYzdgTHM6B8f8tw3Pg0Jc2Pe5UWwSBMp4OnsuR-7P3ACmJXGpRLxdPro9HQ0vL34OspGWUbhq-xHkM7vcH7iP45JQE7ErgfzZowsYuoVSXQfHvk6nVDc5KCz9C4W0B_3v_r0mTee0IT4LG5FDaLLPMVdpsXprNraUAK_y418XBZlQqP5Ahcy9XBZtBsSzwdvDEaMBF0zFHc7ToksfJmU2OaGJE6409mGypDHr2UiWNNuKhfzBWFrrM3qWov6drmggnmbTEmgLQa3xJ_6bnsGl1L7Fd7kOYM2NHguvoovqtogi3x6FTura8VVnstf46qoa7W-qEuWVWxR1Qa5CFqqBIrqMADutqI0YrTvM9w21yT7KQz4YgcrUgC0IXgFdkhsyWsEr5MZjfKWNpRAS0Q2L97Qnry-Fa94WqXCJqxpNReeMCij8pp2Wu9vaGxW10oslfC7YsrKLS0t4hqJcRr4Lq9ug587bxUKvK6lGLPYpiJCUdeKE3l8W2FCVtlK0bjJ7j-FvrdpbdYb30yQhzt_wrgwoPkTyBTBaytap4zED2valtU1oidRugX7C8TbfrJ8GxHU17dRQLV9GwX0HeetsMcbbsx4q_Oywiw82vWO72m8M37h_e5MQfjoO6PzEKL11gErFqOxur2jaHobrUmSBifAku1asZrUK6NqYTva0xIbbaeJCv3PzmY2TZtoeDshcAPO2_qbjZSKUP2cEoYXGkL2NoLrh1MtRNBIC1Ou6YIEXk7tuouX38y9MImBKI_eTjC1G79plLD9z5clOseHeTh4PAyDqX8vEXGFh79MaIIBHe-vqOEd4LUmP2GU7xEkZQkH4tGzS2chg5A3ixKHM4z0MGCJN4LEOviJG0II2wVhBltmB3g8fPeRG8MwitIFJmWH0RIIcNNTEJCbKXh0HganYTTf6HULEkXO585MjmDLpvYKCs9p5dFtjqflh93b0XLfK0d7bXiYC1zvyslPHLdi3eBCK0bXAmF9aMarYyvdEyuQWuBssK5NR5jv_kYJPx5eF7L6GoEsUQ56OSZBuWvrVUxgSXWGr3ZW-LfFGlSs19iCOeXuYkasTmIu57lbi5nfuywpiPoafJ5Y7j6hArXTrDZy362nVj1I6TLSLAe0WkdbupoX1yOHaQSuV1KNBVemqhWNEx_2XKTSn89DFKjXysbWEDiDgnh0FxrocgUUz4WBDlt2xOYpveWXeHcCPjpXPPnnPgzDNEgmlE1LRLaIL_bvfXY95U7sxhaTow3TOAnnV6HnT6E7HgJKwKw7ttrU6zbbdxz5sAabb9iHxY4t9nn-ho8X80UYJRJ9wX94SrAsXJE0pmew4sC7pd5FQue39CXJhsC9BayLMxcBnzMHQYpn4TOm7nJpg_eZjxxIigtvYE8XYcAxRG8ioQxUMo-CT2pMwPwuj6Rxfzzay48qPqcwShqBcZxO9_r03o-rVZwItxxHkq3uQRvjRFR5j9eO6eORZDl7MHPmu-CHHknynmJZf5f8wI0ogbUh5dopCfXcU-1yq0i5SlwROduB39y6595QhC-wwx4Ui6ECoW5CHB_isKtMUGuYMCAxd_TG9B6mRfbGaUCnIQRKnjSBwSXgh0gQoML62BPuxZGkaPqeUHtJ6P2RpFl7PG8jYeLmSNIVrR3XbLnKtfeqokhJKM2F6yxhcL33Xtf_jpWo3JKwi7iNFfW44VfqNYfXF7a03PjncHcNQnsVQm8nIa1GQsMofA7wsAdmEbInChVL8CtdiTcUUlF1a10qpr2jFBTT2ZCCUlmxYoQ4KqG0UzBc3nbOv9dMbLsIEsqYf095naJj3QkYAsoJQjBShfh15LUGYbSTqF6ncxF5ZmDEzyJ_Ee_1vRnfwqQhHvOttEyxN7RM3VWeirEhz77nxRJXNk0pCczj9gmrhVGKBaDKAdfNWBlMMRstWib5QsqNGv1_SdhrEGa75WDULIdJEvkelW6BdV5caPclvce8RmlBmMr6gtD13RaEZpRllV9NyKVVt1qaba2G1TAFGtwns_8BhTbrJIhnrtS_D6RbYH88J2CW72JkaR8cPZq0k5KxrrY6t8LiYGavYn6rsrGtsrwqawR2VC4Qwpi0OpraFJt4X2noX18TrVpNRHfnMgwXewM_xAsaoIhj0MKWAlRb2F3VKQtyZXgzx7CltX2vaHVi7egp_fWlbNdIWbj4A7BM_y0pc75nAn6vWGYZHE9_cv2r-kZbnSnVFBLFRNz_lkidGpGe-ZHHKLqjxYnS3qkfUGlAWbLHj8ekCQuFwFpJ2VRb-MTvNZ2rqtiiAUaVa0RrVk3t_-voSqDNCf9XIvt3xyhOyQcaFwIfH2_uvowv8aaaSI8ITKnIhFRQ5K0o0uSZLLrjqTugNHel1eKdUzanSS2CWoswCL2lVL7UsIal12KdMXBq4loEo6GbMKmHN2vhhWtUi2DVIqCJbhCm3YzQRSQcQatFcOrnDOalA31hiJTOGGpnDK0DBr9R0GlUAqPLqPod593vOGuIljrRR_gVff5JhQsPIOpgf6PPlEmqaamw8IPQo1zV-GsXAppqmdqKgHjtQsAwFPwIRE5AvGYEMG3Hpx3Bg_iExKcwwKseUPmpZDckhJT-pnRALNmPPwVb7YAtrNBO3YI1quKJvUdkrN8d30bEgx0GbzR_o-hixeLEmuez8OlTCC41gmJt_nLMM9oQXIXPfe8JN-jbMGRxkeImiwUNVofvHo0TPyDZvTImLhQc83upeaI7u6ucZJew-e53RueX4qsf1S-GlAEyt4Uf4vEMOSxp4i6hZTUanjhPF5iJh3q8JQtt_ctLvLbPq-LB8uRmkifTK5WnGD5Wv4ogbgZk4y2n1UXl-qkC-L8shbUaZL8eyOsZucOp4e9wK4l2iVMRXznpr3jDGbNWx68VZDfU8f56Nn6K19b5szjCOIbZSK44iM8YKu_nFaU7Ei4eu3ByYgqw6u4IK-iWK9VqZTHZe2FtrmhCPJIQsYwOkZuHfMTIf3HekP8yIvuuC4oPtRx_OrX584nHipSREPZSoSR-UiB-fwFyuQg8-vJxP_BZtSpjGa9_Enf8N0hl-vWr8K1YuSPGE1SEnYZuGhesU8qcK2CkDKiedRnRKsW3sbBKK-vgV2XlMAzwmJKfwYkbT_XsLMOB-abkFYaW4RH8bSxdp_arM5WFMR3yn-A0cBMBJAEhXbzGyhW1N3JxRajKwGNhk3a33SInKZU-sXMk1fwq6a9qycVUr6fFRGtteQ1D6uW-Ru5tQl8f2-4S55QzgXeRpRjphjRznwRctFJoXvyAMAv8swznLyT2QupCLtk4y45Lg_yrvk0S-Q-0tALKC4D_Or0Mni-Bklybe9-QcPaY380Q7iY-3kaU5m4nH2J2-xJfyh-uy1Iqogac3CUmJqOAZIPNPk2nZF-sy8Jj8VwCdHCBxPC-zH5YwwMaiF5Q33XH6emGavUMS7V7lqbrPctSFSh0pWerptxTZEXG0pGdnqLKhg6lamg9RdMVpafoqqny0oJS1wBGNw27pxgykFJMxYRnU0c6pm5DK8ZrPcVWdSx1HVodRdZ7qiJDq6oAFJQ60Fc1TbZ6qm4DPPQHY4DSglZTU7E0NBVLx-7xGBBKR1N6KozehNIxAN42FF4aUGM7toqlA6WjmFjqFvToGFjvmDAXTVZ0LA2YowaDs3vQk2JiCf1CoCgrPR4u9jTN1uQeMECDVkOGfjUYiNXTTNVQoTRVp6dZhqr1dFlRrJ4OTMTSAm7oKmBAacCMgF8Io2uWAiVMBmThmFCaMtbDVKC0FZijbgOlnu6oMBdgLcAY-Gm_noFfjOkZQFSFEkdoAAIvYaY8NoXStgHGsmStZzgWzBoGawOM4ygGliALU9E1G0rLMdFQYMIPlla_uha5RVlPECawmEufPcxOVo8hcBa2Y5Yki_jo8PD5-flgQZJZOKUvPqMHbjg_XABhUIIPXAM_IKXDPvwN7h8G3_q_342I_e37YPl8Dip7MxmMftM-PwYT-9ulI8vff1L1kxXrf_xkw-v4849_jQZXn8_Y4OsX73QyGPwrPP1t9uXx5fbn1_jy-w3zlbMr-kcyDhZn0zk5-7q4Ul-u7ybG0-_zD1fu7R8vn8_PH92l9_PfwXXk3Snat-AlnD4OPqjBB2f6Ix39Fn797n-iVw-6_fVhce0mpG-ES5_dPX4fPRrXyRfT-BkbZz9fLH_6NCLOyB2EL5PfrybJzXeFaN_OnD9ixbgjX65PA_P7zcKk4aXpB08_nk4fYMofhe3IuZZlIuLMpuAtczycjjNzXJw15Q0QkL58EiqNW0hSPMdJlD_n9qlCDMwSGB1un9Aq5dYJf6Cb_c4YLCYn1Hz562cY5nGyJt5-53YVn75n95GPDze-1PkfB4CKVw==
```
