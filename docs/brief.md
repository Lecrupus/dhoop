# Brief

```
Persona & moment:        A 60-plus man in Bihar with high BP, 5:50 AM, 7 °C, tying his shoes for his daily walk.
Pain in units:           Systolic BP +9 mmHg in winter vs summer, same 978 adults (Ludhiana, Goyal 2018); 47,800 deaths in India in 2015 attributable to 0.4–13.8 °C, 29,600 of them at 70+ (Fu 2018, Table 2).
Why existing tools fail: BP apps store numbers, need Bluetooth machines and English; none answers "is it safe to go out in this cold now?" out loud in Hindi.
Real data / device:      Any home BP machine (photo) + Open-Meteo hourly forecast; real elders (team's fathers/grandfathers), Fri–Sun.
The loop:                measure: photo → Bedrock reads numbers
                         decide: rules (ISH bands + symptoms + hourly temp + own normal)
                         act: Polly Hindi voice + colour card
                         verify: Step Functions re-check, family alert until "Maine call kar liya"
AWS AI role:             Bedrock vision reads any BP screen (code can't); Polly speaks Hindi.
Proof moment (filmable): Real reading → photo → Hindi voice says wait/rest → (red) son's phone buzzes until he taps "called".
Counterfactual metric:   Temperature at his usual walk time vs at Dhoop's suggested time ("+X °C warmer walks").
Out of scope:            Medicine advice; diagnosing; Bluetooth device sync.
```
