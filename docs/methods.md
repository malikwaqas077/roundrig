# Methods

## Truck
The steered axle follows the driving line, the drive axle follows the steered axle, and the trailer axles follow the fifth wheel. There is no tyre slip. Dimensions are from the data sheet of the truck in the Eindhoven field test: 3.8 m wheelbase, fifth wheel 0.67 m ahead of the drive axle, 7.5 m from kingpin to trailer axles.

The recordings were split into runs for fitting and 15 runs held back. Fitting the dimensions did not help on the held-back runs, so the data-sheet values are used. Some recordings have GPS drift, so heading is the main score and position is only a guide.

## Real drivers
From openDD I took every entry at seven roundabouts: when a driver reached the line, the gaps that passed, the one taken, and who arrived next. The critical gap is the maximum-likelihood estimate (Troutbeck). Five sites were used to fit and two were held back.

**A known bias.** Only drivers who turned at least one gap down can be used, and they are the choosier ones. A test with a known answer shows that this reads about 8% above the average of all drivers. Simulated drivers are measured in exactly the same way, so comparing the two is fair. Do not take 4.45 s as the need of every driver.

## Human model
Car following uses the Intelligent Driver Model with the constant-acceleration correction. Entry uses a gap drawn for each driver. The input gap was set so that the *measured* result matches openDD.

## Learnt driver
One network (two layers of 64) is shared by all vehicles and trained with PPO against copies of itself, on random roundabouts and traffic. Every 0.2 s it chooses go or give way. The pedals are worked by the same controller as the human model.

Reward, per vehicle and step:
- **own:** progress, less discomfort, less 15 for a crash
- **others:** the same, averaged over the vehicles it is holding up
- **total:** cos(courtesy) x own + sin(courtesy) x others (social value orientation, Schwarting et al. 2019)
- **human:** on entering, the log-probability that a real driver of that class would have taken the gap

A crash ends both journeys and is counted once.

## Safety rule
Fixed, and separate from the network. An entry is refused unless the next vehicle is at least 1.4 s behind the entrant at the merge point, the last one has cleared, and there is room to leave the line. The 1.4 s was chosen on the app's three layouts. The published score covers those three and nine further random layouts that were not used for any choice.

## Dock Gate 1
- **Layout:** OpenStreetMap, converted with `netconvert`. One slip road had no speed limit in the map, so it has the 30 mph of its neighbour.
- **Traffic:** Department for Transport manual counts for the A14 (22 May 2018), Walton Avenue (16 July 2021) and Beach Station Road (8 October 2018). Three different years, one day each.
- **Assumed:** Dock Road was not counted. The other arms fix the difference between its two directions, and a slider sets the quieter one. The split between arms is balanced from arm totals.
- **Yielding:** two SUMO settings were tuned on 17:00 traffic and checked on 08:00 and 13:00 with other seeds.

## Data and licences

| Data | Licence | In this repository |
|---|---|---|
| [openDD](https://arxiv.org/abs/2007.08463), Breuer et al., ITSC 2020 | CC BY-ND 4.0 | Summary figures only |
| [Low-speed field test of an articulated vehicle](https://doi.org/10.4121/4f8a9423-83fc-4263-9bb7-2aa83d73865d), Gosar and Besselink, 2024 | CC BY-ND 4.0 | Summary figures only |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | ODbL | Extract and the network made from it |
| [Road traffic statistics](https://roadtraffic.dft.gov.uk), DfT | OGL v3.0 | Hourly counts for three points |
| DMRB [CD 116](https://www.standardsforhighways.co.uk), National Highways | Crown copyright, OGL v3.0 | Eight rows of table 3.8 |
