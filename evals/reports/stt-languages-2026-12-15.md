# Speech-to-text language benchmark

Run 15 Dec 2026 00:29. Sarvam `saaras:v4` realtime, 8 kHz, the agent's VAD and keyterm settings. Synthetic caller audio (Bulbul v4 voices); noisy = white noise at 15 dB SNR. Entity score = key words and digits found / expected. Language = the code Sarvam returned routes the call to the right tier (English, Hindi and Hinglish may come back as en-IN or hi-IN).

## Clean

| Setting | Group | Lines | Entities | Language right | Errors | Median latency |
| --- | --- | --- | --- | --- | --- | --- |
| hi-codemix | Hinglish | 10 | 19/19 (100%) | not returned | 0 | 564 ms |
| hi-codemix | Hindi | 6 | 10/10 (100%) | not returned | 0 | 582 ms |
| hi-codemix | English | 6 | 11/11 (100%) | not returned | 0 | 568 ms |
| hi-codemix | Other Indian | 11 | 11/11 (100%) | not returned | 0 | 609 ms |
| auto-codemix | Hinglish | 10 | 19/19 (100%) | 10/10 | 0 | 646 ms |
| auto-codemix | Hindi | 6 | 10/10 (100%) | 6/6 | 0 | 585 ms |
| auto-codemix | English | 6 | 11/11 (100%) | 6/6 | 0 | 568 ms |
| auto-codemix | Other Indian | 11 | 11/11 (100%) | 4/11 | 0 | 605 ms |
| auto-transcribe | Hinglish | 10 | 19/19 (100%) | 10/10 | 0 | 600 ms |
| auto-transcribe | Hindi | 6 | 9/10 (90%) | 6/6 | 0 | 602 ms |
| auto-transcribe | English | 6 | 10/11 (91%) | 6/6 | 0 | 618 ms |
| auto-transcribe | Other Indian | 11 | 11/11 (100%) | 4/11 | 0 | 617 ms |

## Noisy

| Setting | Group | Lines | Entities | Language right | Errors | Median latency |
| --- | --- | --- | --- | --- | --- | --- |
| hi-codemix | Hinglish | 10 | 19/19 (100%) | not returned | 0 | 632 ms |
| hi-codemix | Hindi | 6 | 10/10 (100%) | not returned | 0 | 656 ms |
| hi-codemix | English | 6 | 11/11 (100%) | not returned | 0 | 632 ms |
| hi-codemix | Other Indian | 11 | 11/11 (100%) | not returned | 0 | 633 ms |
| auto-codemix | Hinglish | 10 | 19/19 (100%) | 10/10 | 0 | 628 ms |
| auto-codemix | Hindi | 6 | 10/10 (100%) | 6/6 | 0 | 618 ms |
| auto-codemix | English | 6 | 10/11 (91%) | 6/6 | 0 | 593 ms |
| auto-codemix | Other Indian | 11 | 11/11 (100%) | 4/11 | 0 | 638 ms |
| auto-transcribe | Hinglish | 10 | 19/19 (100%) | 10/10 | 0 | 636 ms |
| auto-transcribe | Hindi | 6 | 9/10 (90%) | 6/6 | 0 | 637 ms |
| auto-transcribe | English | 6 | 10/11 (91%) | 6/6 | 0 | 668 ms |
| auto-transcribe | Other Indian | 11 | 11/11 (100%) | 4/11 | 0 | 622 ms |

## Transcripts (clean)

| Line | Setting | Language | Entities | Transcript |
| --- | --- | --- | --- | --- |
| bn-balance | auto-codemix | en-IN | 1/1 | Amar account-e koto taka ache? |
| bn-balance | auto-transcribe | en-IN | 1/1 | Amar accounte koto taka ache? |
| bn-balance | hi-codemix | - | 1/1 | मेरे account में कितना पैसा है? |
| en-balance | auto-codemix | en-IN | 2/2 | What is my savings account balance? |
| en-balance | auto-transcribe | en-IN | 2/2 | What is my savings account balance? |
| en-balance | hi-codemix | - | 2/2 | What is my savings account balance? |
| en-block | auto-codemix | en-IN | 2/2 | Please block my debit card ending 9249. |
| en-block | auto-transcribe | en-IN | 1/2 | Please block my debit card ending nine two four nine. |
| en-block | hi-codemix | - | 2/2 | Please block my debit card ending 9249. |
| en-ecom | auto-codemix | en-IN | 1/1 | Disable e-commerce transactions on my card. |
| en-ecom | auto-transcribe | en-IN | 1/1 | Disable e-commerce transactions on my card. |
| en-ecom | hi-codemix | - | 1/1 | Disable e-commerce transactions on my card. |
| en-emi | auto-codemix | en-IN | 2/2 | When is my next EMI due? |
| en-emi | auto-transcribe | en-IN | 2/2 | When is my next EMI due? |
| en-emi | hi-codemix | - | 2/2 | When is my next EMI due? |
| en-fd | auto-codemix | en-IN | 2/2 | What is the interest rate on a one year fixed deposit for senior citizens? |
| en-fd | auto-transcribe | en-IN | 2/2 | What is the interest rate on a one year fixed deposit for senior citizens? |
| en-fd | hi-codemix | - | 2/2 | What is the interest rate on a 1 year fixed deposit for senior citizens? |
| en-person | auto-codemix | en-IN | 2/2 | I want to talk to a person. |
| en-person | auto-transcribe | en-IN | 2/2 | I want to talk to a person. |
| en-person | hi-codemix | - | 2/2 | I want to talk to a person. |
| gu-balance | auto-codemix | en-IN | 1/1 | Mara khatama ketlu balance che? |
| gu-balance | auto-transcribe | en-IN | 1/1 | Maara khaatama ketlu balance che? |
| gu-balance | hi-codemix | - | 1/1 | मेरे खाते में कितना balance है? |
| hi-emi | auto-codemix | en-IN | 1/1 | Meri agli kist kab bharni hai? |
| hi-emi | auto-transcribe | en-IN | 1/1 | Meri agli kist kab bharni hai? |
| hi-emi | hi-codemix | - | 1/1 | मेरी अगली किस्त कब भरनी है? |
| hi-fd | auto-codemix | hi-IN | 2/2 | 1 साल की सावधि जमा पर ब्याज दर क्या है? |
| hi-fd | auto-transcribe | hi-IN | 2/2 | 1 साल की सावधि जमा पर ब्याज दर क्या है? |
| hi-fd | hi-codemix | - | 2/2 | 1 साल की सावधि जमा पर ब्याज दर क्या है? |
| hi-money | auto-codemix | en-IN | 2/2 | Mere khate mein kitna paisa hai? |
| hi-money | auto-transcribe | en-IN | 1/2 | Mere khaate mein kitna paisa hai? |
| hi-money | hi-codemix | - | 2/2 | मेरे खाते में कितना पैसा है? |
| hi-person | auto-codemix | hi-IN | 1/1 | मुझे ग्राहक सेवा अधिकारी से बात करनी है। |
| hi-person | auto-transcribe | hi-IN | 1/1 | मुझे ग्राहक सेवा अधिकारी से बात करनी है। |
| hi-person | hi-codemix | - | 1/1 | मुझे ग्राहक सेवा अधिकारी से बात करनी है। |
| hi-stolen | auto-codemix | hi-IN | 2/2 | मेरा card चोरी हो गया है, उसे block कर दीजिए। |
| hi-stolen | auto-transcribe | hi-IN | 2/2 | मेरा कार्ड चोरी हो गया है, उसे बंद कर दीजिए। |
| hi-stolen | hi-codemix | - | 2/2 | मेरा card चोरी हो गया है, उसे block कर दीजिए। |
| hi-txn | auto-codemix | en-IN | 2/2 | Mere pichhle 5 len-den bataiye. |
| hi-txn | auto-transcribe | en-IN | 2/2 | Mere pichle 5 len-den bataiye. |
| hi-txn | hi-codemix | - | 2/2 | मेरे पिछले 5 लेनदेन बताइए। |
| hx-agent | auto-codemix | en-IN | 1/1 | Mujhe kisi agent se baat karni hai. |
| hx-agent | auto-transcribe | en-IN | 1/1 | Mujhe kisi agent se baat karni hai. |
| hx-agent | hi-codemix | - | 1/1 | मुझे किसी agent से बात करनी है। |
| hx-atm | auto-codemix | en-IN | 2/2 | ATM par mera card use nahi hona chahiye. |
| hx-atm | auto-transcribe | en-IN | 2/2 | ATM par mera card use nahi hona chahiye. |
| hx-atm | hi-codemix | - | 2/2 | ATM पर मेरा card use नहीं होना चाहिए। |
| hx-balance | auto-codemix | en-IN | 2/2 | Mere savings account ka balance kitna hai? |
| hx-balance | auto-transcribe | en-IN | 2/2 | Mere savings account ka balance kitna hai? |
| hx-balance | hi-codemix | - | 2/2 | मेरे savings account का balance कितना है? |
| hx-block | auto-codemix | en-IN | 2/2 | Mera debit card block kar do. |
| hx-block | auto-transcribe | en-IN | 2/2 | Mera debit card block kar do. |
| hx-block | hi-codemix | - | 2/2 | मेरा debit card block कर दो। |
| hx-correct | auto-codemix | hi-IN | 2/2 | नहीं नहीं, दूसरा card जो 2345 पर खत्म होता है। |
| hx-correct | auto-transcribe | hi-IN | 2/2 | नहीं नहीं, दूसरा कार्ड जो 2345 पर खत्म होता है। |
| hx-correct | hi-codemix | - | 2/2 | नहीं नहीं, दूसरा card जो 2345 पर खत्म होता है। |
| hx-credit | auto-codemix | en-IN | 2/2 | Credit card ka outstanding amount bataiye. |
| hx-credit | auto-transcribe | en-IN | 2/2 | Credit card ka outstanding amount bataiye. |
| hx-credit | hi-codemix | - | 2/2 | Credit card का outstanding amount बताइए। |
| hx-emi | auto-codemix | en-IN | 2/2 | Meri EMI kab due hai? |
| hx-emi | auto-transcribe | en-IN | 2/2 | Meri EMI kab due hai? |
| hx-emi | hi-codemix | - | 2/2 | मेरी EMI कब due है? |
| hx-ending | auto-codemix | hi-IN | 2/2 | card ending 4761 वाला block करना है। |
| hx-ending | auto-transcribe | hi-IN | 2/2 | कार्ड एंडिंग 4761 वाला ब्लॉक करना है। |
| hx-ending | hi-codemix | - | 2/2 | card ending 4761 वाला block करना है। |
| hx-fd | auto-codemix | en-IN | 2/2 | Fixed deposit par kitna interest milega? |
| hx-fd | auto-transcribe | en-IN | 2/2 | Fixed deposit par kitna interest milega? |
| hx-fd | hi-codemix | - | 2/2 | Fixed Deposit पर कितना interest मिलेगा? |
| hx-online | auto-codemix | hi-IN | 2/2 | मेरे debit card पर online payments बंद कर दो। |
| hx-online | auto-transcribe | hi-IN | 2/2 | मेरे डेबिट कार्ड पर ऑनलाइन पेमेंट्स बंद कर दो। |
| hx-online | hi-codemix | - | 2/2 | मेरे debit card पर online payments बंद कर दो। |
| kn-balance | auto-codemix | en-IN | 1/1 | Nanna khaateyalli eshtu balance ide? |
| kn-balance | auto-transcribe | en-IN | 1/1 | Nanna khaateyalli eshtu balance ide? |
| kn-balance | hi-codemix | - | 1/1 | मेरे खाते में कितना balance है? |
| mr-balance | auto-codemix | en-IN | 1/1 | Mazhya khatyat kiti shillak aahe? |
| mr-balance | auto-transcribe | en-IN | 1/1 | Mazhya khatyat kiti shillak aahe? |
| mr-balance | hi-codemix | - | 1/1 | मेरे खाते में कितना शिल्लक है? |
| mr-lost | auto-codemix | mr-IN | 1/1 | माझे debit card हरवले आहे, ते block करा. |
| mr-lost | auto-transcribe | mr-IN | 1/1 | माझे डेबिट कार्ड हरवले आहे, ते बंद करा। |
| mr-lost | hi-codemix | - | 1/1 | माझे debit card हरवले आहे, ते block करा. |
| mr-person | auto-codemix | mr-IN | 1/1 | मला bank-च्या अधिकाऱ्याशी बोलायचे आहे. |
| mr-person | auto-transcribe | mr-IN | 1/1 | मला बँकेच्या अधिकाऱ्याशी बोलायचे आहे. |
| mr-person | hi-codemix | - | 1/1 | मला bank-च्या अधिकाऱ्याशी बोलायचे आहे. |
| pa-balance | auto-codemix | en-IN | 1/1 | Mere khate vich kinna bakaya hai? |
| pa-balance | auto-transcribe | en-IN | 1/1 | Mere khate vich kinna bakaya hai? |
| pa-balance | hi-codemix | - | 1/1 | मेरे खाते में कितना बकाया है? |
| pa-lost | auto-codemix | en-IN | 1/1 | Mera debit card gum ho gaya hai. |
| pa-lost | auto-transcribe | en-IN | 1/1 | Mera debit card gum ho gaya hai. |
| pa-lost | hi-codemix | - | 1/1 | मेरा debit card गुम हो गया है। |
| ta-balance | auto-codemix | ta-IN | 1/1 | என் கணக்கில் எவ்வளவு இருப்பு உள்ளது? |
| ta-balance | auto-transcribe | ta-IN | 1/1 | என் கணக்கில் எவ்வளவு இருப்பு உள்ளது? |
| ta-balance | hi-codemix | - | 1/1 | मेरे account में कितना balance है? |
| ta-block | auto-codemix | en-IN | 1/1 | En debit card-ai mudakkavum. |
| ta-block | auto-transcribe | en-IN | 1/1 | En debit cardai mudakkavum. |
| ta-block | hi-codemix | - | 1/1 | एन debit card-ऐ मुदकवम। |
| te-balance | auto-codemix | te-IN | 1/1 | నా ఖాతాలో ఎంత balance ఉంది? |
| te-balance | auto-transcribe | te-IN | 1/1 | నా ఖాతాలో ఎంత బ్యాలెన్స్ ఉంది? |
| te-balance | hi-codemix | - | 1/1 | ना खाते में कितना balance है? |
