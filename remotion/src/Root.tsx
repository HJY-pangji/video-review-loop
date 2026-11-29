import {AbsoluteFill, Composition, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

// 세로 1080x1920, 3초 자막 애니메이션 테스트
const Caption: React.FC<{text: string}> = ({text}) => {
	const frame = useCurrentFrame();
	const {fps, durationInFrames} = useVideoConfig();
	const pop = spring({frame, fps, config: {damping: 12}});
	const fadeOut = interpolate(frame, [durationInFrames - 15, durationInFrames], [1, 0], {extrapolateLeft: 'clamp'});
	return (
		<AbsoluteFill style={{backgroundColor: '#0b1b3a', justifyContent: 'flex-end', alignItems: 'center', paddingBottom: 360}}>
			<div
				style={{
					opacity: fadeOut,
					transform: `translateY(${(1 - pop) * 120}px) scale(${0.8 + pop * 0.2})`,
					backgroundColor: '#ffd400',
					color: '#000',
					fontSize: 96,
					fontWeight: 900,
					fontFamily: 'Malgun Gothic, sans-serif',
					padding: '28px 56px',
					borderRadius: 24,
				}}
			>
				{text}
			</div>
		</AbsoluteFill>
	);
};

export const Root: React.FC = () => (
	<Composition
		id="CaptionTest"
		component={Caption}
		durationInFrames={90}
		fps={30}
		width={1080}
		height={1920}
		defaultProps={{text: '자막 테스트'}}
	/>
);
