import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";

export default function NewsPortal() {
    const [stories, setStories] = useState([]);

    useEffect(() => {
        async function fetchStories() {
            try {
                const res = await fetch(
                    "https://backend-api-623122955409.asia-south2.run.app/api/stories?min_sources=2"
                );
                const data = await res.json();
                if (data.stories) {
                    // Sort stories so the one with the highest article_count comes first
                    const sorted = data.stories.sort(
                        (a, b) => (b.article_count || 0) - (a.article_count || 0)
                    );
                    setStories(sorted);
                }
            } catch (error) {
                console.error("Error fetching stories:", error);
            }
        }
        fetchStories();
    }, []);

    return (
        <div className="min-h-screen bg-[#0D0D0D] text-[#F2F2F2] font-sans">
            {/* Header */}
            <header className="sticky top-0 z-50 bg-[#0D0D0D] border-b border-[#023059] shadow-md">
                <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
                    <motion.h1
                        className="text-3xl font-serif tracking-wide text-[#F2F2F2]"
                        initial={{ opacity: 0, y: -20 }}
                        animate={{ opacity: 1, y: 0 }}
                    >
                        The Daily Chronicle
                    </motion.h1>

                    <nav className="flex gap-6 text-[#B4C0D9]">
                        <a href="#" className="hover:text-[#F2F2F2] transition">Home</a>
                        <a href="#" className="hover:text-[#F2F2F2] transition">Politics</a>
                        <a href="#" className="hover:text-[#F2F2F2] transition">Business</a>
                        <a href="#" className="hover:text-[#F2F2F2] transition">Tech</a>
                        <a href="#" className="hover:text-[#F2F2F2] transition">Opinion</a>
                    </nav>

                    <Input
                        type="text"
                        placeholder="Search..."
                        className="w-48 bg-[#023059] border-none text-[#F2F2F2] placeholder-[#B4C0D9]"
                    />
                </div>
            </header>

            {/* Hero Section */}
            <section className="max-w-7xl mx-auto px-6 py-12 grid md:grid-cols-2 gap-8 items-center">
                <motion.div
                    initial={{ opacity: 0, x: -40 }}
                    animate={{ opacity: 1, x: 0 }}
                >
                    <h2 className="text-4xl font-serif mb-4 text-[#B4C0D9]">Breaking News</h2>
                    <p className="text-[#F2F2F2] mb-6">
                        Stay ahead with real-time updates from across the globe. Reliable, in-depth, and always accessible.
                    </p>
                    <Button className="bg-[#BF1111] hover:bg-red-700 text-white px-6 py-2 rounded-2xl shadow-lg">
                        Read Now
                    </Button>
                </motion.div>
                <motion.div
                    className="h-64 bg-[#023059] rounded-2xl shadow-lg"
                    initial={{ opacity: 0, x: 40 }}
                    animate={{ opacity: 1, x: 0 }}
                />
            </section>

            {/* News Grid */}
            <section className="max-w-7xl mx-auto px-6 py-12 grid md:grid-cols-3 gap-8">
                {stories.length > 0 ? (
                    stories.map((story, index) => (
                        <Card
                            key={story._id}
                            className={`bg-[#0D0D0D] border border-[#023059] rounded-2xl shadow-md hover:shadow-lg transition ${
                                index === 0 ? "md:col-span-2 md:row-span-2" : ""
                            }`}
                        >
                            <CardContent className="p-0">
                                {/* Image */}
                                {story.thumbnail && (
                                    <img
                                        src={story.thumbnail}
                                        alt={story.main_headline}
                                        className={`w-full object-cover rounded-t-2xl ${
                                            index === 0 ? "h-[32rem]" : "h-48"
                                        }`}
                                        onError={(e) => {
                                            e.currentTarget.src =
                                                "https://placehold.co/600x400/0D0D0D/F2F2F2?text=No+Image";
                                        }}
                                    />
                                )}
                                <div className="p-6">
                                    <h3
                                        className={`font-serif mb-2 text-[#B4C0D9] ${
                                            index === 0 ? "text-3xl" : "text-xl"
                                        }`}
                                    >
                                        {story.main_headline}
                                    </h3>
                                    <p className="text-[#F2F2F2] mb-4 line-clamp-3">
                                        {story.summary || "A timeless platform for news."}
                                    </p>
                                    <a
                                        href={`story.html?id=${story._id}`}
                                        className="text-[#BF1111] hover:underline"
                                    >
                                        Read more
                                    </a>
                                </div>
                            </CardContent>
                        </Card>
                    ))
                ) : (
                    <p className="col-span-full text-center text-[#B4C0D9]">
                        Loading stories...
                    </p>
                )}
            </section>

            {/* Footer */}
            <footer className="bg-[#023059] py-6 mt-12">
                <div className="max-w-7xl mx-auto px-6 flex justify-between text-[#F2F2F2]">
                    <p className="font-serif">© 2025 The Daily Chronicle</p>
                    <div className="flex gap-6">
                        <a href="#" className="hover:text-[#B4C0D9]">Privacy</a>
                        <a href="#" className="hover:text-[#B4C0D9]">Terms</a>
                        <a href="#" className="hover:text-[#B4C0D9]">Contact</a>
                    </div>
                </div>
            </footer>
        </div>
    );
}
