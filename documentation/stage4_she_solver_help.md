# Understanding the SHE Solver: Physics, Limits, and Linear Algebra

This stage of the pipeline involves taking the windowed, smoothed and origin-aligned audio data in the complex frequency domain and solving for the **Spherical Harmonic (SH) coefficients**. This is the mathematical engine of the project. It translates discrete microphone measurements into a continuous 3D sound field and separates the loudspeaker's direct sound from the room's acoustic reflections.

To use this solver effectively, it is helpful to understand how to balance its settings, why certain limits are enforced, and how the underlying processing choices impact your final results.

---

### 1. Matrix Condition vs. Fit Residual Error
When evaluating the quality of a solve, the user can monitor two metrics that are displayed as the solve progresses and as summary plots at completion.

* **Fit Residual Error (%):** This is the difference between your raw microphone data and the sound field rebuilt by the solver. A lower percentage means the solver's mathematical model closely matches reality.
* **Matrix Condition Number:** This represents the stability of the linear algebra. A well-conditioned matrix (low number) means the data is over-determined and robust. An ill-conditioned matrix (high number) means the math is fragile.

**The Balancing Act:** It is very easy to drive the Fit Residual Error down to near zero simply by cranking the **Order N** higher. However, doing so rapidly destroys the Matrix Condition. The solver begins applying massive, non-physical values to the coefficients. This occurs if the solver attempts to fit components not supported by the level of spatial sampling (noise or aliasing). You must balance Order N to achieve the lowest residual error while keeping the matrix well-conditioned, indicating the math is describing real, physical coherent sound fields.

### 2. Establishing the Order N Ceiling
Before the solver can run, it requires a maximum Order N to act as a hard cap on what spatial detail the input data can support. As established in the Stage 3 Optimizer process, this **"Tipping Point"** is identified specifically by looking at the RFT range for the point where the internal-to-external fields energy ratio is at its peak before declining due to ill-conditioning. Once this stable ceiling is established, we still need to decide how the Stage 4 solver "Climbs" to that target: the rate at which order N grows with frequency.

### 3. The Rate of Growth: $kr$ vs. Source Complexity
Determining how rapidly $N$ increases is a balance between the physical size of the grid and the actual complexity of the loudspeaker radiation.

**The Grid Size Demand ($kr + x$)**
Spatial complexity grows faster with frequency for larger measurement grids. If we compare two spheres—one small and one large—a fixed angle range projected from the centre (for example 10 degrees) corresponds to a greater physical arc-distance along the surface of the larger sphere.

This increased distance allows for greater phase variation in the sound on the surface of the larger sphere compared with the smaller one—enabling tighter lobes and more complex spatial structure per degree. This is the meaning of angular spatial detail. This behaviour is governed by the wavenumber $k$ and the grid radius $r$:

$$kr = \frac{2\pi r}{\lambda}$$

The industry standard for a stable, high-resolution solve is $kr + 2$.

**The Internal Source vs. External Field**
It is critical to distinguish between the complexity of the **Internal Source** (the speaker) and the **External Field** (the room):

* **The External Field:** Reflections arrive from all angles across the entire sampled volume, requiring high spatial resolution ($N$) to map correctly. A larger measurement grid will contain a more complex ‘room field’.
* **The Internal Source:** The speaker's complexity on the other hand is not tied to the measurement grid size. It is defined by the source's physical size relative to the wavelength. Driver size, baffle dimensions, horns, and cabinet edges all contribute. In fact, as the distance from the source increases, the complexity typically drops because we move toward far-field plane-wave conditions at high frequencies.

In many cases, the internal source is spatially "simpler" than the room field, especially as the grid gets larger. While the grid radius grows (increasing $kr$ demand), the speaker remains a constant size. It is therefore optimal to keep measurement grids as tight to the DUT dimensions as practically possible to minimize this complexity gap.

It is this internal to external complexity relationship that makes it difficult to define an ideal rate of climb for order N that applies to all measurement grids and DUTs. Be reassured that in practice, provided the maximum supported order N is not exceeded, the rate of climb vs. frequency primarily serves as a fine-tuning parameter, rather than a factor that fundamentally determines the quality of the result.

### 4. User Controls: Adjusting the "Climb"
The solver provides two primary ways to adjust the growth rate of Order $N$ to prevent over-fitting simple sources while maintaining room rejection.

**The $kr + x$ Offset**
The user can adjust the "Stability Offset" (the $+2$ in $kr+2$).

* **Higher Offset (e.g., $+2$):** Pushes the Order $N$ growth higher earlier in the frequency range. This is the default and prioritises room field separation. The cost is possibly over-fitting of the simple internal sources leading to artifice in the response.
* **Lower Offset (e.g., $+0$):** Damps the growth rate, protecting simple internal sources from being over-fitted by high-order harmonics too early. This may occur if the measurement grid is large or the source spatially simple. The cost may be reduced room field separation.

### Optimise Order Growth Before Solve

Choosing the maximum order sets the ceiling for Stage 4. However, there is still the question of how quickly order N grows with increasing frequency. A common starting rule is KR+offset, such as KR+2. This links the chosen order to the wavelength and measurement grid radius. It is a good starting point but it can rise too quickly with frequency. Allowing higher orders too early can make the solve ill-conditioned, even when the selected maximum order is appropriate.

Enabled by default in Advanced Settings. Before the full solve, Stage 4 builds a fresh KR+offset schedule using the current **Target N Max**, measurement grid, speed of sound, and selected origin settings. This also works when the maximum N is entered manually rather than chosen in Stage 3.

The first N=4 entry provides the condition reference. The target band is one fifth to ten times that reference. Higher orders are tested against a ceiling of 10 times that reference; values below the displayed target band are also accepted. Each transition can move no later than three times its original entry frequency, using the last available solve bin at or below that deadline. Delays are anchored to the original schedule and do not compound.

For each order above N=4, the optimizer checks its earliest permitted entry and up to five later candidates (1.15?, 1.5?, 2?, 2.5? and 3? the original frequency), mapped to available bins and bounded by the deadline. It refines an observed crossing of the ceiling with up to two bisection checks. Orders never activate before the previous order.

If none of the tested frequencies meets the ceiling, the order activates at its deadline anyway. The console reports **delay limit reached - condition target exceeded**, and higher orders continue to be considered. Deadlines beyond the solve range are clamped to its final bin, where several orders can activate together. The optimizer still respects the KR and measurement-grid limits, and checks transition points rather than guaranteeing conditioning throughout the frequency range.

**Use manual order table** is off by default. Selecting it uses your entered table and turns off **Optimise order growth before solve**. Selecting optimisation turns off manual mode. Both checkboxes remain available so you can switch directly between them; the table editor is available in manual mode. Uncheck both to use pure KR growth. Optimized schedules stay behind the scenes and never replace or edit your manual table. If no valid N=4 reference exists, the optimizer reports this and uses the current KR schedule.

Below: Matrix condition number for Target N Max = 12 using the KR rule.

![Matrix condition number using the KR rule](./images/order_n_growth_kr.png)

Below: Matrix condition number after optimising the order N growth rate.

![Matrix condition number after growth optimisation](./images/order_n_growth_optimized.png)

**The Manual Order Table**
For advanced control, a manual frequency-to-order mapping can be used.

### 5. Verification and Interpretation
To assess the quality of the solve beyond simple residual error and matrix condition metrics, users can study the quality of sound field separation by exporting pressures for both internal and external fields:

* **External Field above RFT Range:** Above the RFT, the external field should be near the environment noise floor (typically -25dB to -30dB) as the reflections should have been removed by windowing and only noise remains.
* **External field below RFT Range:** There are room modes and reflections in this range. A higher SPL here suggests the solver was able to separate more of the room field, but only provided the following:
* **Internal Field:** The internal field response appears anechoic, smooth and physically plausible.
* **Watch out for:** Peaks or dips that show up in both external and internal responses. This suggests ill-conditioning where the solver incorrectly assigned energy to both fields to make the total fit error lower at the measurement surface.

### 6. Linear vs Logarithmic Frequency Resolution
Many acoustic analysis tools downsample high-resolution FFT data, that is intrinsically on a linear frequency axis, into logarithmic bins (like 1/6th octave), both for visual reasons and to save CPU time in processing. This solver, however, computes the full linear FFT bins across the entire spectrum.

**The Advantages of Linear Processing:**
* **Phase Coherence:** Solving every linear bin preserves the continuous phase relationship of the data originating from the FFT process.
* **Time-Domain Reversibility:** Because we maintain the full linear complex frequency response, we can easily perform an Inverse FFT (IFFT) on the separated outgoing field to generate a clean, reflection-free Impulse Response (IR). If we solved logarithmically, the results would need to be interpolated from log back to a linear scale—this back and forth of dense-to-sparse frequency grids is a lossy process introducing error.

**The HF Cap:**
While we process linear bins, the solver implements an optional High-Frequency (HF) cap. If you input a 96 kHz sample rate measurement, there is no value in solving thousands of ultrasonic frequency bins. At those ultra-short wavelengths, the physical measurement grid is far too sparse to support field separation. Capping the maximum frequency saves CPU time. A modern multi-core processor is able to process the dense linear solve in a reasonable timeframe – expect from 5 minutes to 30 minutes depending on the maximum length of window (and thus FFT) used in the stage 1 FDW processing.

### 7. The Physics and the Mathematics
HALS uses the engineering FFT convention throughout. The forward transform uses $e^{-j\omega t}$ and synthesis uses $e^{+j\omega t}$. With this pair, a delay $\tau$ multiplies the spectrum by $e^{-j\omega\tau}$.

**The loudspeaker field.** Outside the source, HALS uses the outgoing spherical Hankel function $h_n^{(2)}(kr)=j_n(kr)-i y_n(kr)$, where $i$ denotes the imaginary unit. Its far-field radial phase varies as $e^{-ikr}$. Combined with positive-time synthesis, a point of constant phase moves toward increasing radius. The first-kind function $h_n^{(1)}=j_n+i y_n$ describes the incoming radial solution. Textbooks that use $e^{-i\omega t}$ for synthesis reverse those direction assignments.

**The room field.** HALS represents sources outside the measurement volume with spherical Bessel functions $j_n(kr)$, which remain finite at the expansion origin. Each radial mode satisfies $j_n=(h_n^{(1)}+h_n^{(2)})/2$. For example, a plane wave from a distant source can enter one side of the measurement volume and leave the other. Its energy flows locally even though its net time-averaged flux through a closed surface in a source-free, lossless region is zero.

### 8. The Case for SFS in the RFT Range

1. **External sound.** Windowing can exclude delayed reflections while leaving coherent sound from an external source. The regular basis gives the solver a way to represent that contribution.
2. **Propagation.** Outgoing and regular modes have different radial dependence. A fit that assigns room sound to the loudspeaker can match pressures at the microphones yet predict incorrect levels and phase at another radius.
3.  **The Transition:** SFS is desirable below the RFT range; if it was not used above the RFT range, a merge would be required between the dual and single basis data. Ensuring such a transitional merge is always accurate presents a challenge.

### Conclusion: Robustness Through Field Separation
To ensure a stable coherent reconstruction, it is most robust to fit the full frequency range using the **Dual Basis ($h_n^{(2)}$ and $j_n$)**, performing sound field separation, even if the windowed RFT range appears extremely clean and high in SNR.

In real-world applications, this means your External Field will not drop to theoretical zero in the RFT range; instead, it will sit at a realistic baseline representing the ambient background noise floor of your environment. This provides a more accurate, physically grounded internal source field that remains stable across all propagation distances.


### Opening Analysis after the solve

Stage 4 and Analysis automatically use optimized Stage 2 origins when available,
falling back to the original origins otherwise.

Stage 4 saves the coefficients without reconstructing an Analysis sphere.
Choose the Analysis workspace or the Analysis button below the Stage 4 results
when you are ready to inspect them. The first analysis of newly generated
coefficients opens Analysis Import Settings so you can choose the sphere radius,
angular sampling, frequency bins and other reconstruction options. Cancelling
leaves reconstruction unstarted. Returning to an already analysed revision reuses
its sphere; running Stage 4 again requires a new first-use choice.

Export evaluates the coefficients directly and does not need an Analysis sphere.

The Analysis sphere is always centred at (0, 0, 0). Capture padding defaults to
50 samples; enable **Edit capture padding** in Analysis Import Settings only
when you need to change the number of samples removed.

<!-- help-group: process -->
