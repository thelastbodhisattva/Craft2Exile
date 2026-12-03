# Invoker Storm Wave (Weapon Swap)

- **Patch Version:** `0.5.5.10` (PoB2 Tree `0_5`)
- **Class / Ascendancy:** Monk / Invoker (Level 90)
- **Config Profile:** `pinnacle_boss_clean` (clean pinnacle boss, no inflated flasks/shock)
- **Verification:** PASSED (Round-trip stat drift: 0.0000%)

## Engine-Verified Pinnacle Combat Stats

| Metric | Value |
| --- | --- |
| Combined DPS | 10,219.4 |
| Full DPS | 16,890.6 |
| Hit Damage / Speed | 4,728.1 @ 2.16/s |
| Crit Chance / Multi | 11.0% / 261% |
| Life / Energy Shield / Mana | 2,688 / 310 / 966 |
| Armour / Evasion | 342 / 738 |
| Total EHP | 7,129 |
| Max Hits (Phys / Fire / Cold / Light / Chaos) | 3,197 / 11,300 / 11,300 / 11,310 / 6,269 |
| Resistances (F / C / L / Ch) | 75% / 75% / 75% / 52% |
| Attributes (STR / DEX / INT) | 127 (req 5) / 166 (req 157) / 117 (req 86) |
| Spirit (Unreserved / Total) | 119 / 149 |

## Gem Setup

- **Main Quarterstaff Skill [Weapon Set 1]:** `Storm Wave` + Elemental Focus, Concentrated Area, Close Combat I
- **Weapon Set 2 Boss Finisher [Weapon Set 2]:** `Falling Thunder` + Concentrated Area, Heft
- **Spirit Reservation: Herald of Thunder:** `Herald of Thunder` + no supports

## Equipment & Crafting Affixes

- **Weapon 1** (RARE Aegis Quarterstaff, ilvl 82): **Tempest Quarterstaff**
  - Prefix `LocalIncreasedPhysicalDamagePercent8`: 177% increased Physical Damage
  - Suffix `LocalIncreasedAttackSpeed8`: 28% increased Attack Speed
- **Weapon 1 Swap** (RARE Aegis Quarterstaff, ilvl 82): **Stormcaller Quarterstaff**
  - Prefix `LocalIncreasedPhysicalDamagePercent8`: 177% increased Physical Damage
  - Suffix `LocalIncreasedAttackSpeed8`: 28% increased Attack Speed
  - Suffix `Dexterity8`: +33 to Dexterity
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
  - Suffix `FireResist8`: +44% to Fire Resistance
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

- **Synergy:** Removing support gem 'Concentrated Area (Main Quarterstaff Skill)' drops pinnacle DPS by 23.4% (EHP delta +0.0%).
- **Synergy:** Removing support gem 'Elemental Focus (Main Quarterstaff Skill)' drops pinnacle DPS by 19.6% (EHP delta +0.0%).
- **Synergy:** Removing item slot 'Gloves: Brawler Grips' drops pinnacle DPS by 17.3% (EHP delta -11.0%).
- **Synergy:** Defensive anchor 'Body Armour: Bastion Regalia' contributes 26.5% of pinnacle EHP (Life -238, ES -91).
- **Synergy:** Defensive anchor 'Helmet: Crown of Resolve' contributes 24.9% of pinnacle EHP (Life -191, ES -68).
- **Conflict:** Zero-impact slot detected: 'Concentrated Area (Weapon Set 2 Boss Finisher)' (support_gem) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'Heft (Weapon Set 2 Boss Finisher)' (support_gem) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'Weapon 1 Swap: Stormcaller Quarterstaff' (item_slot) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'Faith is a Choice' (ascendancy_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'Ascendancy Node 27686' (ascendancy_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: '...and I Shall Rage' (ascendancy_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Zero-impact slot detected: 'One with the Storm' (passive_node) shows +0.00% DPS and +0.00% EHP delta in PoB2.
- **Conflict:** Tight attribute requirements (DEX (+9 margin)): gear swaps can disable gems or equipment.
- **Conflict:** Physical max-hit vulnerability (3,197 under pinnacle boss hits) compared to Life+ES pool (2,998).

## Paired Endgame Atlas Skill Tree Profile (Isolated from Character Math)

- **Strategy:** Expedition & Waystone Sustain
- **Rationale:** Balanced clear and survivability maximize high-tier Waystone sustain and crafting currency.
- **Atlas Nodes (7):** Valuable Paths, Pathkeepers, Competing Explorers, Archaeological Interest, Enigmatic Intensification, Atop the World, Close to the Surface

## Path of Building (PoE 2) Import Code

```text
eNrtXFtz2z6uf64_hSY7-1Q30f3SSXfHca49SZrGadP2pUNbtK1allxdkrqf_gCkJEuOZFNOd0_OfzcPikzhB4IACYIgpcN__pr70gONYi8M3u0p-_KeRINR6HrB5N3ep7vTN_beP__RObwhyfTD-Cj1fHyi_qPz6pD9kEg8ooHb90kcX5M5fbd3ETyEMxrtSaMpicgoodElfaB-L03Cq9AFgjHxYwqPV5CrMJjtST6SvdtzQII58YJBOJrR5CwK0wXItSclJJrQ5HMuqfwdyh48-siZ3t2enOyBVK8Ob3yypNEgIYkUw-XdXg9aRyb0mMzhChjipwDQLdXely3ZtE3VstS9g43gozSKk904DBaUugVI3VdMRVeNJuqbiJ6Mx3SUeA-0H3lJf0qC0apORWkCtia-Sv3EW_gemqoQzmyEnD9lL8tNxHdhQvzjm0GJVlWcfc2SFVuTbWszLkwKXGMN914yPfJBszvUgtiLSeAldEfwTejFYfCM9pWhjU3sp74PY02I9pbGNHogiVcVq5l3OB96wU7a60WUfBjzTnpLXC-Nr2gS0bjgY-ybTdgrEpB-GK_sa-qbSG9oBM4lqSDkLYABHYXgj8oQRbP3NU1RBaqqZ9BY56U3puKUrZqTAdpKs1s7TgaidK0Z7ybQPYlaULZSbAZoI80tuH0xykGY-oKUycrvKqrVPLB_likb541j-mvFzjQ3sKtQGo0VXwSlAaRskq9MaZvNAj6E6J62a-Yu8oZpQgUI0ZuenN8UlJYCM7Kt644uy5bjNM6x02XsjYh_RX5583QOM9sdmdGVZJriWM1jbDJNAnDLTWBF0ZRGiU-9iG4Ayhv8te_uBpySMG5CmqrpNDtFLzgngdsbjVII45ar6pxmT3pMollA41h0woIJSBgxWHgQtazE0J3NlJ-CKKujpClhTOZSVl3L2bdNw7IUW1FlW9nkglfhlGnbG6LC0VukvghGpYlqE9-aBm2qASG34OQwgB36VBjTrIMNAR-vbEKDrMal2Gx1SeloegY97ZaIDHicqAsqp9nLMeUicVm5G7nW6HYD_yqihZoQWK8mCFE2VtdSUycBjSbLwdSjvlvya0L0uWx9shCBMmWX8UJKr1bYquOUoS3VgnO_yDSJdPVSQSS5KUpo25QHEpfnREvb7DAyejENPxCXri3ZGrlfUVhLtULcROEPXKb67WDQDN9vj9ixtmM69hEWYv-ASXtle8va3zCNcdj6erd5RTQP01WMpunqRiNyciEb5pEKzzzcUjcdVWKoxr5Y5BCO_HA0W2uIvBXFdN4K2ksSMpodh-6EikJYJa0QVfkG6WIBPhgHhCgDjL8g8vBKAbplbCf-AKO57A0dY1OcJlzBini9AkPZGn8K17KGWK9qc-S4VouhClAL11CY8wrc5RymUJYquwpLLnpfa9REBXQ_BdfwKYZWDmae76_q3tccbUOuLabQb2qzGI2JidPUr6a2TNuR901Zlg1NtqyNsPrMT8aRSS7FeL0hEUD2pBgcxYiyu2zRGEZz6Z480C1ZG3GWp4RlmaS7aRq4pVygaVrKvqo6tulsWEmFj2DrKWZmBSL4MjUsSbZ7sdOIBr-Xwvwr5EIVnAQuLG6gCwjXsY6oq-YoHY9jaQjXSxgO7_bOIQL3XSkcr5Q8CudDkvDH8CuNYpr94CzuvDnMyHF8TBIiudnS-TOJPBIkCkuHrxWqrDCmJBpNc7arX2jkIfjnjP_hAcvd412f-KOYVXkRLNJEClhCfu7Fo-_YAEyuY0-J2HbAyenpSf_u4vNJJmUZwjrZ9yCdD7F9_P9qzhzwWRja7ftkEVO32Abw4JZ10wHFORcqS4cxp36399mjj-zhMU2I58dC3GCZm2fqy7wYn9UzEU4QBo4iD7tFmdHJfIEdmbrYLcREYintJ8JwSTBURHOLaYpvJpRZ8Zm3T-KExcAiXPpsIV1mgiViTbmYL4i_ptqsTNjUd8sF5cp7qpQEnsUQJnljbySu4NLuREU3efJChAfbTqjieZEImG8JVNFZmZBW2XbEmlZ5mVD_oiOyrKJ5kQi4WENVGRTFYQDaFeJ04tOe5-OkvGbZ6zBgnR28SEEgwvAK_BCPEtYYfkimNMqfiHCCUcLTivGT0ZOXC-mK5XcqasISobaw5EUZykrERr33ZMRmZUJmqSQDKq6s_ETQI66xuE0Db8SKRfB5PFnhwMoEzZgttSom5GVCmsjX2xUlZIVCA4257N5D6LlPvc36w2czZCuwPyAXrrH-AJtiMS3E69Qn8WxttGVljfAkSjegP8H630uWz2OC4_V5HHDYPo8Dxo5zIfTtkzDmdmPwskIWEe16xRMa74wvot-dOfAYfWc4W0IITx3QY3F9Vzd3FI-ex2uQpMExqGTzqFg1aotUAr5DnBefaFs1lI__bJPoqWvjD57PCMKAc9F4s5FTkT04p8THMxmh_zyG67tkAiZo5IUp4HRBAjfn9qFNlN-svTCJgSlbvR1jqjl-lpQw_c-XJT6HB_ly8LAfBmNvIhF-EIn9GNAEF3SsvqKEVYCns7zEp2yOIKmfMCK2eh7RaejDkjdbJfanuNLDBUv8ZJFYRz8YhbCEbQOYwpTZgh4PAXiojX4YRekCk8T9aAkMmOspGMjNHFw6D4PTMJo_qXUDiKLm82AmB9iyqW2BsDRbvrrNcVq-674ZlsdeOWybeJieXK_KMQ0B1A12tEI6AcC6aMZW2Uqn3QqQAOaJ6kQqwgz8PSVsn3rdyOo2BlnqHsblLQnKVVtbkaCSagu3VlbEt0UfVKxtasE0d3szI6qVmcupd2Ezs5OjpQGibqPPc93tG1RAW7XqSTpeuGnVrZ02kmY5oFU_2lDVvDjk2U8jCL2S6lpw5aqEeBx7MOcil958HqJBXSEfW8PgDC7EpbvwwJAroLhLDXz8ZUs0S-ktP8W7M_AwuGLJv9GsH6ZBMqD-uMRkg_lib-L5H8YsiH0yxeSwfhon4fwqdL0xVMeWgBIoa-ivJvW6yfYVAx_UoNmEfVDM2HyeZ7_w9mK-CKNEor_wH24SLItQJI3pGfQ4iG6pe5HQ-R39lWQisGgBy-IsRMD7LECQ4mn4iKm73NoQfeaSA0t-8A786SIMGILXxhPKwCWLKFijbgm43-Vb6bZ3e9K5o_MFjRPpYwpS0gic43jc6dGJF1eLGBPmOd5KttqBZz5josodVnpLf76VLKcDLfe9EcShbyW5o1jW3yUvGEWUQN-Q8tEp8eHZUe3yU55yldhAZGoHfTPvnkdDEf7A3aeiM1Qo1KcUhwcodlUJao0S2A4QCOZDp3phinitaVISSsfQSyhK_Ic0s0ahielOq9HdEYlZkHxLJ6AJ0unBWIH-KZ2RaNjJpk7QjmN3uJeUuJt8KzmKmC5tuarL16qioErmfGUhYe6h81rX_46F6PskPm3gLF-UYzxUKdccVl5MNeWH_y4Vr1HoYkbQa4zQj8LHAPfCoBWh_0A7Z5EXsGZdkXhWMoOqr5vBtHc0g2I6T8ygVDoyFxHF4k5tDI7d3az615qJzy6ChPq-N6G87P9oCGy3zxqFIWZBo24YReQR3Q8YbhF3btOAjsNoAkoEz57CzCjdR7AEXVlSV9YNqagdljaWMG8MP01zV8MqxhPD9lw3ltiw05SS5Vzmv7CYO62YE6qMcN3NlckUc4PHM6vmbhrb_5-6wRqFKdZRzNq5KvJcKt2B6ty4c0wmExqNwzCBfhDSUgdRzCce11B36xGaUTZWfkQkN1ddd2l0u6rJy3HpXHmg6FgOjaPBJJlKJHD_QgPeqrMjblFTbxJId2CDeE6CTm8Yo157EBfTRMxUxvrg1ZlT5vtYnYo3rhrItspGq3QUsBIzBsRD0monL3fDuYn-g4el3RRCSpdhuOgceSEeawFPfAs-UtCOqoATVp2yPVdeOIsiBV3va0Wrs27LAOqvb2Wnxsp8PXAE3unfZWWm98zArxXLLJPjnlk-LNcipk0hVpMP_uubVJFrbHrmRa5PMUotNuI6p15ApSPqJx22qygN_JBbTMjMpioQKr_WdDZWeb4aaFS5xramkMv9jxykzfskWxIirw7RnJIHPC44Hm9vhp9uL_GAH88qcaRUJJAqEHUjRBo8kkUtTt6EU3eANFel1-LOqT-nSS1AqwUche5SKp8FWUMZtagzH4KbuBZgNlQTJvX0Vi09D5FqAXYtAH10gzGdZkAbkzCAVgtQ6hHoX1pUwD2R0hqhtkZoLRDsJEYrqTiijVS9lu3utWz1JZ204o_0K_7sixoXLlDU0b6nj9SXVMWxYUQGoUuZ_2A_2zDQVMvUVgz4zzYMdNO21RUD_jNjgNkG1uwIbvjHQ67DAI_IQOF1yXFISCn9TWkBLDmQP4JuIzR3QztVC-6oiuOTD8_0vzq8i4gLUwyeBL-nGGTFfKef5bnw7jqEoBpJsTT_cch2AnCh_thzH3CGvgtDPy62BshiQYPVoQWXxokXkOw8ns8PYhyy87z5BkF2xjvJDq-z6e-Mzi_5R1-q34opE2RxC9v8ZDsL0KXJaAlPVtKwDYd0gTsYUI6ni-FZ7_IS33ZgRfHR8vhmkG9CVApPcR1Z_SAGP1GRyVvejuCF67sxEAH7KfTVIHvpIi_3yRCbhi9SV_LyUvaKCn7kprfSDVPMWhk7jpGd7Mdz_5n8FI_7l6KEV4fQHGnETzBkGpX38oLS4ZIR7lcxfrwN0O2GxC8YlwuLGtabO-H-5oomxCUJ4R3pAAQ4YCLDDVtg8pdUsm_6oO1wiOP7b9W3WH5WzIsMkHnBgb9_wd9VAWNcBC799W4v8PxqUaYnVv7AX4iosMkG1MvQU3yw6qsnPktQEf80HKVxoS-lrK6CRsqIGnTGmVY5Pk9_VV5ZBS9Wl_0wwB1dtl3JD4fV67NMJ-HXbLZotEyP5M_T6Tq3F69VP4xpn72u1KBOJJA4hXSxTZcrbs9U44pRVYOH3A3t7q-zBQu6flU6CuMY1rCBF09R1h1cdj5FMZ_NKvpDhq7YtLB02fxChs58dvYaYPGCWq3jfvKuYL2tq7yeZ-c1uQ5elvL-63v-uFZLSj2n4wY18icbNYckz9MWcvjDvoVvdkilr7W9lWreDn1mZPgnvUztdLKrk-FN_TDe7GVqFFJv6TV2z7V2VbbdLc44ZwZvY0suab01i9e27yJK3yqqbZkvyMKFgXvsY6CwXFxeUddL2DdZam28elyYtmzZ_HFu0pKdaqp4yaYydVlTXrapPgVDPO3SA4dEmsZkRiPlRLVWqzDaaLpqlS_Gfnms5odJKa1eGDRL2mfbky_RqFzpmZzlnEODWatpiSTyZs0j0qe0TF5j3-ba_2UWZo-32vhpDL5mY7458V9D_3lDZ7f5uWOeEsRb9I55apCJmL1ZhD_KH5XONrFI4Ttw-zgKCBc2DGZq9inpfPuC_ygRKeyD0njUc5m9Mc4yzqGLWUJNNbuWqnYVG25URdG6qmGrXU01lK6mK05Xlw24qLLW1XXD7OqGBhfLMruGYypd2zCdrqPretcxNKPrOI7eVWRFU-CqmXivATf8JqQBV8Ox4WoBBzaDdxXNYFdLg3JdNS24aqYGV12HcsOyAGXJKvCxFAVoLFXHKxSBwCaIqNiOCvSOCjSqbOpOlyXsu6pm2FZX1VV2tWxomw5E0Dhdg6eGYVh4NY2uapn4FHjivWXD1VE0UINjgSSaDKRwNYFek23Z7mqKBShNZeUqo9FlaJ0GOgKVGbZjdjVTdaDc0izQpGUoelezdaS0bbx3ZA24OTpIriuyiupFnYBkoDfQsmIyXePVtIHGlEFm3TQMvNqgTx2qNeAKInZ1W0F627KA0oZqurojw9VQZNCVoWqO0zU0VbbwCjzhClIZmmPKXUM3QcOGAbLD1TSB3rCgjYZp60BvWQrQMJkNMK-NJgf7mrIJWjJBSTZcYX7vmmA6q2tqNrSRT_jga3BTl0TLXrUrM6-0vgmcwFgofdg8O3R5-On2krueaZIs4rcHB4-Pj_sLkkzDMf3l-XR_FM4PFsAYxtAbNoDfIKeDHvwdTcL-t4-nZ73k4vxiMj3qT79exY_K8NiJP5Jfp-HJcDL4eeS-v_gymxn9T9_fG1fhuO99uDy-Su487evV7FHpH9__vLZi_ez3NL355vQnJ5f0o3p0-n72YwgD-vLstL_4TI9GF4o1_nr9fno_vyZfnc8_tPvH-fDYj70v59fuybV2r42P6OnUPv1iR-Pv6Ymm33_7cexd__p2bs_Cn_c3BoW1gfrtu3l0unjoLxamNoum5LccfSHJ8n_MEysJ0--DN9Oh9eHBGJ6Tq-XDb2f88STpfZXjH59nziRVv9x9C671G_3e8h9Sb2AOrOSYviGW8yArY197M7VBK-_ecfeUa_aw2HVXyg6BDXw2PHKHVtCpOR0fbVlvwv5S3eOKs1_43ieegoyzSaQ4x5Q_kGBJcs1Z4vyXFPdxEuX3uVetMANnCq6SeVX0pblPxU_mZF_-AT_PGDW_jvE7DPMdGI3_-sJmA7z7mr0heHjw5Nv__wuZEpMM
```
